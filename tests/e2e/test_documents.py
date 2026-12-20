"""Kho tài liệu qua API thật: nạp, hàng chờ, khởi động lại, hết hạn, xóa vĩnh viễn, upload xấu.

REQUIREMENTS §1, §6; SECURITY §2.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from app.stats.vietnam_day import vietnam_today
from helpers import (
    BANG_DIEM,
    CHAM_DIEM,
    HOC_PHI,
    LICH_DANG_KY,
    PII_LIST,
    Q_GRADUATE,
    QUY_CHE_2025,
    QUY_CHE_2026,
    E2EApp,
    Env,
)

pytestmark = pytest.mark.e2e


class SimulatedCrash(BaseException):
    """Giả lập tiến trình chết giữa chừng: BaseException không bị `except Exception` nuốt."""


def _chunk_ids_in_db(app: E2EApp, version_id: str) -> list[str]:
    rows = app.sql(
        "SELECT chunk_id FROM document_chunks WHERE version_id = %s ORDER BY chunk_index",
        (version_id,),
    )
    return [str(row[0]) for row in rows]


def test_nap_bi_ngat_giua_chung_khoi_dong_lai_giu_job_id_va_khong_trung_chunk(
    app: E2EApp, env: Env
) -> None:
    group = app.make_group()
    submitted = app.upload(QUY_CHE_2026, group)
    assert submitted.status_code == 202
    job_id = submitted.json()["job_id"]

    real_index = env.indexer.index_version

    def crash_after_indexing(version_id: str, chunks: object) -> None:
        real_index(version_id, chunks)  # type: ignore[arg-type]
        raise SimulatedCrash

    env.indexer.index_version = crash_after_indexing  # type: ignore[method-assign]
    with pytest.raises(SimulatedCrash):
        app.worker.run_once()
    env.indexer.index_version = real_index  # type: ignore[method-assign]

    # trạng thái sau khi chết: job đang processing, đã có chunk và vector nhưng chưa công bố
    assert app.sql("SELECT status FROM ingestion_jobs WHERE job_id = %s", (job_id,)) == [
        ("processing",)
    ]
    version_id = str(
        app.sql("SELECT version_id FROM ingestion_jobs WHERE job_id = %s", (job_id,))[0][0]
    )
    first_ids = _chunk_ids_in_db(app, version_id)
    assert first_ids
    assert app.sql(
        "SELECT publish_status FROM document_versions WHERE version_id = %s", (version_id,)
    ) == [("pending",)] or app.sql(
        "SELECT publish_status <> 'published' FROM document_versions WHERE version_id = %s",
        (version_id,),
    ) == [(True,)]
    assert app.uploads_files() == []

    # khởi động lại tiến trình mới trên cùng dữ liệu
    env.close_app(app)
    restarted = env.start()
    restarted.worker.recover()
    restarted.drain()  # luồng nền của tiến trình mới có thể đã xử lý xong trước đó

    job = restarted.job(job_id)
    assert job["status"] == "ready"
    assert job["job_id"] == job_id
    second_ids = _chunk_ids_in_db(restarted, version_id)
    assert second_ids == first_ids  # chunk_id ổn định, không nhân đôi
    assert len(set(second_ids)) == len(second_ids) == job["chunk_count"]
    assert env.indexer.dense.count() == len(second_ids)
    assert env.indexer.dense.chunk_ids(version_id) == set(second_ids)
    assert restarted.today_stats()["ingestions"] == 1
    assert restarted.uploads_files() == [f"{version_id}.txt"]
    assert list(restarted.settings.temp_dir.glob("*")) == []


def test_nap_nhieu_tep_chay_tuan_tu_theo_thu_tu_gui(app: E2EApp) -> None:
    group = app.make_group()
    samples = (QUY_CHE_2026, HOC_PHI, CHAM_DIEM)
    responses = [app.upload(sample, group) for sample in samples]
    assert [r.status_code for r in responses] == [202, 202, 202]
    assert [r.json()["queue_position"] for r in responses] == [1, 2, 3]
    job_ids = [r.json()["job_id"] for r in responses]

    assert app.worker.run_once() is True
    states = [app.job(job_id)["status"] for job_id in job_ids]
    assert states == ["ready", "queued", "queued"]
    assert [app.job(job_id)["queue_position"] for job_id in job_ids[1:]] == [1, 2]
    # tệp thứ hai chưa có trong kho tài liệu công bố
    assert app.client.get("/documents", headers=app.admin.headers).json()["total"] == 3
    assert app.sql(
        "SELECT count(*) FROM document_chunks WHERE version_id IN"
        " (SELECT version_id FROM ingestion_jobs WHERE job_id = %s)",
        (job_ids[1],),
    ) == [(0,)]

    assert app.worker.run_once() is True
    assert [app.job(job_id)["status"] for job_id in job_ids] == ["ready", "ready", "queued"]
    assert app.worker.run_once() is True
    assert app.worker.run_once() is False
    assert [app.job(job_id)["status"] for job_id in job_ids] == ["ready"] * 3
    finished = [app.job(job_id)["finished_at"] for job_id in job_ids]
    assert finished == sorted(finished)
    assert app.today_stats()["ingestions"] == 3


def test_nap_lai_cung_phien_ban_khong_tao_ban_trung(app: E2EApp, env: Env) -> None:
    group = app.make_group()
    first = app.ingest(QUY_CHE_2026, group)
    chunks = env.indexer.dense.count()
    again = app.upload(QUY_CHE_2026, group)
    assert again.status_code == 200
    assert again.json()["job_id"] == first["job_id"]
    changed = app.upload(QUY_CHE_2026, group, content=b"Noi dung khac hoan toan")
    assert changed.status_code == 409
    assert changed.json()["code"] == "version_conflict"
    app.drain()
    assert env.indexer.dense.count() == chunks
    assert app.today_stats()["ingestions"] == 1


def test_xoa_vinh_vien_don_het_tep_chunk_vector_va_ghi_nhat_ky(app: E2EApp, env: Env) -> None:
    group = app.make_group()
    app.ingest(QUY_CHE_2026, group)
    app.ingest(HOC_PHI, group)
    student = app.provision("xoa@example.com", "student", "K2022")
    url = app.file_url_of(QUY_CHE_2026.doc_id, QUY_CHE_2026.version)
    version_id = str(
        app.sql(
            "SELECT version_id FROM document_versions WHERE doc_id = %s", (QUY_CHE_2026.doc_id,)
        )[0][0]
    )
    assert app.client.get(url, headers=student.headers).status_code == 200
    assert len(app.uploads_files()) == 2

    # sinh viên và không đăng nhập không xóa được
    assert (
        app.client.delete(f"/documents/{QUY_CHE_2026.doc_id}", headers=student.headers).status_code
        == 403
    )
    assert app.anon.delete(f"/documents/{QUY_CHE_2026.doc_id}").status_code == 401
    assert app.client.get(url, headers=student.headers).status_code == 200

    deleted = app.client.delete(f"/documents/{QUY_CHE_2026.doc_id}", headers=app.admin.headers)
    assert deleted.status_code == 204

    assert app.client.get(url, headers=student.headers).status_code == 404
    assert app.client.get(url, headers=app.admin.headers).status_code == 404
    assert app.sql("SELECT count(*) FROM document_chunks WHERE version_id = %s", (version_id,)) == [
        (0,)
    ]
    assert app.sql("SELECT count(*) FROM documents WHERE doc_id = %s", (QUY_CHE_2026.doc_id,)) == [
        (0,)
    ]
    assert env.indexer.dense.count(version_ids=[version_id]) == 0
    assert env.indexer.dense.chunk_ids(version_id) == set()
    assert not env.indexer.bm25.current().chunk_ids_of(version_id)
    assert len(app.uploads_files()) == 1  # chỉ còn tệp học phí
    assert app.sql("SELECT count(*) FROM document_cleanup") == [(0,)]
    audit = app.sql(
        "SELECT actor_user_id, result FROM admin_audit_log WHERE action = 'document.delete'"
    )
    assert audit == [(app.admin.user_id, audit[0][1])] and len(audit) == 1

    # xóa lần hai và tài liệu còn lại không bị ảnh hưởng
    again = app.client.delete(f"/documents/{QUY_CHE_2026.doc_id}", headers=app.admin.headers)
    assert again.status_code == 404
    assert app.stats()["documents"]["total"] == 1
    # mô hình chỉ có thể trích nguồn còn lại (học phí); nội dung đã xóa không còn trong prompt
    env.models.keywords = ("Học phí",)
    after = app.ask(student, Q_GRADUATE).json()
    assert "145 tín chỉ" not in env.models.prompt_text
    assert all(c["doc_id"] != QUY_CHE_2026.doc_id for c in after.get("citations", []))


def test_khong_xoa_duoc_tai_lieu_dang_cho_nap(app: E2EApp) -> None:
    group = app.make_group()
    submitted = app.upload(QUY_CHE_2026, group)
    assert submitted.status_code == 202
    busy = app.client.delete(f"/documents/{QUY_CHE_2026.doc_id}", headers=app.admin.headers)
    assert busy.status_code == 409
    assert busy.json()["code"] == "document_busy"
    app.drain()
    assert (
        app.client.delete(
            f"/documents/{QUY_CHE_2026.doc_id}", headers=app.admin.headers
        ).status_code
        == 204
    )


def test_het_han_sua_ngay_het_han_thi_khong_truy_xuat_va_khong_mo_tep(
    app: E2EApp, env: Env
) -> None:
    group = app.make_group()
    app.ingest(QUY_CHE_2026, group)
    student = app.provision("hethan@example.com", "student", "K2022")
    url = app.file_url_of(QUY_CHE_2026.doc_id, QUY_CHE_2026.version)
    env.models.keywords = ("145 tín chỉ",)
    assert app.ask(student, Q_GRADUATE).json()["status"] == "answered"
    assert app.client.get(url, headers=student.headers).status_code == 200

    expired = (vietnam_today() - timedelta(days=1)).isoformat()
    patched = app.client.patch(
        f"/documents/{QUY_CHE_2026.doc_id}/versions/{QUY_CHE_2026.version}",
        json={
            "title": QUY_CHE_2026.title,
            "cohorts": list(QUY_CHE_2026.cohorts),
            "effective_date": QUY_CHE_2026.effective_date,
            "expires_on": expired,
        },
        headers=app.admin.headers,
    )
    assert patched.status_code == 200, patched.text

    env.models.prompts.clear()
    result = app.ask(student, Q_GRADUATE).json()
    assert result["status"] != "answered"
    assert "145 tín chỉ" not in env.models.prompt_text
    denied = app.client.get(url, headers=student.headers)
    assert denied.status_code == 404
    assert denied.json()["code"] == "not_found"
    versions = app.versions(QUY_CHE_2026.doc_id)
    assert versions[0]["retrievable"] is False
    assert app.sql(
        "SELECT count(*) FROM admin_audit_log WHERE action = 'document.version_update'"
    ) == [(1,)]

    invalid = app.client.patch(
        f"/documents/{QUY_CHE_2026.doc_id}/versions/{QUY_CHE_2026.version}",
        json={
            "title": QUY_CHE_2026.title,
            "cohorts": list(QUY_CHE_2026.cohorts),
            "effective_date": QUY_CHE_2026.effective_date,
            "expires_on": QUY_CHE_2026.effective_date,
        },
        headers=app.admin.headers,
    )
    assert invalid.status_code == 422


def test_ban_chua_hieu_luc_va_ban_da_het_han_khong_duoc_truy_xuat(app: E2EApp, env: Env) -> None:
    group = app.make_group()
    future = (vietnam_today() + timedelta(days=10)).isoformat()
    app.ingest(QUY_CHE_2026, group, effective_date=future, version="2099.1")
    student = app.provision("tuonglai@example.com", "student", "K2022")
    url = app.file_url_of(QUY_CHE_2026.doc_id, "2099.1")
    env.models.keywords = ("145 tín chỉ",)
    assert app.ask(student, Q_GRADUATE).json()["status"] != "answered"
    assert "145 tín chỉ" not in env.models.prompt_text
    assert app.client.get(url, headers=student.headers).status_code == 404
    # điều kiện hiệu lực áp dụng cho cả admin (SECURITY §2): cùng trả 404
    assert app.client.get(url, headers=app.admin.headers).status_code == 404


def test_tat_context_thi_khong_truy_xuat_nhung_nguoi_co_quyen_van_mo_duoc_tep(
    app: E2EApp, env: Env
) -> None:
    group = app.make_group()
    app.ingest(QUY_CHE_2026, group)
    student = app.provision("context@example.com", "student", "K2022")
    env.models.keywords = ("145 tín chỉ",)
    assert app.ask(student, Q_GRADUATE).json()["status"] == "answered"
    url = app.file_url_of(QUY_CHE_2026.doc_id, QUY_CHE_2026.version)

    off = app.client.patch(
        f"/documents/{QUY_CHE_2026.doc_id}",
        json={"group_id": group, "access_role": "student", "context_enabled": False},
        headers=app.admin.headers,
    )
    assert off.status_code == 200, off.text
    env.models.prompts.clear()
    assert app.ask(student, Q_GRADUATE).json()["status"] != "answered"
    assert "145 tín chỉ" not in env.models.prompt_text
    assert app.client.get(url, headers=student.headers).status_code == 200

    # tắt context ở cấp nhóm cũng loại tài liệu
    on = app.client.patch(
        f"/documents/{QUY_CHE_2026.doc_id}",
        json={"group_id": group, "access_role": "student", "context_enabled": True},
        headers=app.admin.headers,
    )
    assert on.status_code == 200
    assert app.ask(student, Q_GRADUATE).json()["status"] == "answered"
    group_off = app.client.patch(
        f"/document-groups/{group}",
        json={"name": "Nhóm e2e", "context_enabled": False},
        headers=app.admin.headers,
    )
    assert group_off.status_code == 200, group_off.text
    env.models.prompts.clear()
    assert app.ask(student, Q_GRADUATE).json()["status"] != "answered"
    assert "145 tín chỉ" not in env.models.prompt_text


# ---- upload xấu (SECURITY §2) ----------------------------------------------


def test_tep_vuot_30mb_bi_tu_choi_413_va_khong_de_lai_gi(app: E2EApp) -> None:
    group = app.make_group()
    response = app.upload_raw(
        content=b"a" * (30 * 1024 * 1024 + 1), filename="lon.txt", mime="text/plain", group_id=group
    )
    assert response.status_code == 413
    assert response.json()["code"] == "file_too_large"
    assert set(response.json()) == {"code", "message", "request_id"}
    assert app.sql("SELECT count(*) FROM ingestion_jobs") == [(0,)]
    assert list(app.settings.temp_dir.glob("*")) == []
    assert app.uploads_files() == []


@pytest.mark.parametrize(
    ("filename", "mime", "content"),
    [
        ("chay.exe", "application/octet-stream", b"MZ\x90\x00"),
        ("gia-pdf.pdf", "application/pdf", b"day khong phai pdf"),
        (
            "gia-docx.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            b"khong phai zip",
        ),
        ("sai-mime.txt", "application/pdf", b"noi dung van ban"),
        ("nhi-phan.txt", "text/plain", b"abc\x00\x01\x02"),
    ],
    ids=["exe", "pdf-gia", "docx-gia", "mime-sai", "txt-nhi-phan"],
)
def test_sai_loai_hoac_mime_bi_tu_choi_415(
    app: E2EApp, filename: str, mime: str, content: bytes
) -> None:
    group = app.make_group()
    response = app.upload_raw(content=content, filename=filename, mime=mime, group_id=group)
    assert response.status_code == 415
    assert response.json()["code"] == "unsupported_media_type"
    assert app.sql("SELECT count(*) FROM ingestion_jobs") == [(0,)]
    assert list(app.settings.temp_dir.glob("*")) == []
    assert app.uploads_files() == []


@pytest.mark.parametrize(
    ("filename", "mime", "content"),
    [
        (
            "hong.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            b"PK\x03\x04hong",
        ),
        ("hong.pdf", "application/pdf", b"%PDF-1.4 hong"),
        ("rong-van-ban.pdf", "application/pdf", b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"),
    ],
    ids=["docx-hong", "pdf-hong", "pdf-khong-co-lop-van-ban"],
)
def test_tep_hong_hoac_khong_trich_duoc_van_ban_bi_loai_va_khong_truy_xuat(
    app: E2EApp, env: Env, filename: str, mime: str, content: bytes
) -> None:
    group = app.make_group()
    response = app.upload_raw(content=content, filename=filename, mime=mime, group_id=group)
    # API.md: lỗi tệp phát hiện sau khi nhận tác vụ nằm trong kết quả của tác vụ
    assert response.status_code == 202, response.text
    app.drain()
    job = app.job(response.json()["job_id"])
    assert job["status"] == "failed"
    assert job["error"]["code"] == "invalid_input"
    assert app.sql("SELECT count(*) FROM document_chunks") == [(0,)]
    assert env.indexer.dense.count() == 0
    assert app.uploads_files() == []
    assert app.stats()["documents"]["chunks"] == 0
    assert app.today_stats()["ingestions"] == 0
    assert app.today_stats()["ingestion_errors"] == 1


def test_danh_sach_du_lieu_ca_nhan_bi_loai_truoc_khi_vao_chi_muc(app: E2EApp, env: Env) -> None:
    group = app.make_group()
    response = app.upload_raw(
        content=PII_LIST.read_bytes(), filename=PII_LIST.name, mime="text/plain", group_id=group
    )
    assert response.status_code == 202
    app.drain()
    job = app.job(response.json()["job_id"])
    assert job["status"] == "failed"
    assert job["error"]["code"] == "personal_data_detected"
    assert env.indexer.dense.count() == 0
    assert app.sql("SELECT count(*) FROM document_chunks") == [(0,)]
    assert app.uploads_files() == []
    assert list(app.settings.temp_dir.glob("*")) == []
    assert app.today_stats()["ingestion_errors"] == 1


def test_chi_admin_duoc_nap_va_xoa_tai_lieu(app: E2EApp) -> None:
    group = app.make_group()
    student = app.provision("quyen-sv@example.com", "student", "K2022")
    lecturer = app.provision("quyen-gv@example.com", "lecturer")
    for actor_headers in (student.headers, lecturer.headers):
        denied = app.upload(BANG_DIEM, group, headers=actor_headers)
        assert denied.status_code == 403
        assert denied.json()["code"] == "forbidden"
    assert app.upload(BANG_DIEM, group, headers={}).status_code == 401
    assert app.sql("SELECT count(*) FROM ingestion_jobs") == [(0,)]
    app.ingest(BANG_DIEM, group)
    for headers in (student.headers, lecturer.headers):
        assert (
            app.client.delete(f"/documents/{BANG_DIEM.doc_id}", headers=headers).status_code == 403
        )
    assert app.stats()["documents"]["total"] == 1


def test_mat_tep_nguon_khi_khoi_dong_lai_thi_job_failed_source_missing(
    app: E2EApp, env: Env
) -> None:
    group = app.make_group()
    submitted = app.upload(HOC_PHI, group)
    assert submitted.status_code == 202
    job_id = submitted.json()["job_id"]
    for temp in app.settings.temp_dir.glob("*"):
        temp.unlink()

    env.close_app(app)
    restarted = env.start()
    restarted.worker.recover()
    restarted.drain()

    job = restarted.job(job_id)
    assert job["status"] == "failed"
    assert job["error"]["code"] == "source_missing"
    assert env.indexer.dense.count() == 0
    assert restarted.sql("SELECT count(*) FROM document_chunks") == [(0,)]
    assert restarted.uploads_files() == []
    assert restarted.today_stats()["ingestion_errors"] >= 1


def test_ban_het_han_va_khoa_khac_khong_lot_vao_cau_tra_loi(app: E2EApp, env: Env) -> None:
    group = app.make_group()
    for sample in (QUY_CHE_2025, QUY_CHE_2026, LICH_DANG_KY):
        app.ingest(sample, group)
    student = app.provision("khoa@example.com", "student", "K2022")
    env.models.keywords = ("tín chỉ",)
    answered = app.ask(student, Q_GRADUATE).json()
    assert answered["status"] == "answered"
    assert {c["version"] for c in answered["citations"]} == {QUY_CHE_2026.version}
    assert "150 tín chỉ" not in env.models.prompt_text
    assert LICH_DANG_KY.title not in env.models.prompt_text
    assert all(c["doc_id"] != LICH_DANG_KY.doc_id for c in answered["citations"])
