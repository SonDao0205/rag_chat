"""Hàng chờ nạp, idempotent, phục hồi, công bố, thống kê (P2-E)."""

from __future__ import annotations

from datetime import timedelta

from app.documents.catalog.public import can_open_file, eligible_version_ids, read_chunks
from app.documents.ingestion.worker import stable_chunk_id
from tests.documents.conftest import DocsApp
from tests.documents.helpers import TODAY, drain, make_group, upload


def test_upload_accepted_then_ready(docs_app: DocsApp) -> None:
    group_id = make_group(docs_app)
    response = upload(docs_app, group_id=group_id)
    assert response.status_code == 202
    body = response.json()
    assert (body["status"], body["queue_position"], body["version"]) == ("queued", 1, "v1")
    job_url = f"/documents/jobs/{body['job_id']}"
    assert docs_app.client.get(job_url, headers=docs_app.headers).json()["status"] == "queued"

    drain(docs_app)
    job = docs_app.client.get(job_url, headers=docs_app.headers).json()
    assert job["status"] == "ready" and job["chunk_count"] == 2
    assert job["queue_position"] is None and job["finished_at"] is not None
    assert (
        docs_app.client.get("/documents/jobs/job_nope", headers=docs_app.headers).json()["message"]
        == "Không tìm thấy tác vụ nạp."
    )
    stats = docs_app.client.get("/admin/stats", headers=docs_app.headers).json()
    assert stats["documents"]["total"] == 1 and stats["documents"]["chunks"] == 2
    assert stats["documents"]["by_format"] == {"pdf": 0, "docx": 0, "txt": 1}
    assert stats["documents"]["indexed_ratio"] == 1.0
    assert sum(day["ingestions"] for day in stats["daily"]["items"]) == 1


def test_requires_admin_and_rejects_bad_files(docs_app: DocsApp) -> None:
    group_id = make_group(docs_app)
    anon = docs_app.client.get("/documents")
    assert anon.status_code == 401
    too_big = upload(docs_app, group_id=group_id, content=b"a" * (30 * 1024 * 1024 + 1))
    assert too_big.status_code == 413 and too_big.json()["message"] == "Tệp vượt giới hạn 30 MB."
    assert not list(docs_app.settings_temp.glob("*"))
    with docs_app.connect() as conn:
        assert conn.execute("SELECT count(*) FROM ingestion_jobs").fetchone() == (0,)
    exe = upload(docs_app, group_id=group_id, filename="a.exe")
    assert exe.status_code == 415
    fake_pdf = upload(docs_app, group_id=group_id, filename="a.pdf", content=b"not a pdf")
    assert fake_pdf.status_code == 415
    assert fake_pdf.json()["message"] == "Chỉ chấp nhận PDF có lớp văn bản, DOCX hoặc TXT."
    bad_meta = upload(docs_app, group_id=group_id, effective_date=TODAY, expires_on=TODAY)
    assert bad_meta.status_code == 422
    assert bad_meta.json()["message"] == (
        "Tệp hỏng, không trích xuất được văn bản hoặc metadata không hợp lệ."
    )
    assert upload(docs_app, group_id="nope").status_code == 422
    assert not list(docs_app.settings_temp.glob("*"))


def test_idempotent_and_version_conflict(docs_app: DocsApp) -> None:
    group_id = make_group(docs_app)
    first = upload(docs_app, group_id=group_id).json()
    again = upload(docs_app, group_id=group_id)
    assert again.status_code == 202 and again.json()["job_id"] == first["job_id"]
    drain(docs_app)
    ready = upload(docs_app, group_id=group_id)
    assert ready.status_code == 200
    body = ready.json()
    assert body["status"] == "ready" and body["queue_position"] is None
    assert body["job_id"] == first["job_id"] and body["file_url"].startswith("/uploads/")
    clash = upload(docs_app, group_id=group_id, content=b"Khac hoan toan.")
    assert clash.status_code == 409 and clash.json()["code"] == "version_conflict"
    day = upload(docs_app, group_id=group_id, version="v2", content=b"Khac.")
    assert day.status_code == 409 and day.json()["code"] == "effective_date_conflict"
    assert not list(docs_app.settings_temp.glob("*.part"))


def test_existing_document_keeps_group_and_role(docs_app: DocsApp) -> None:
    group_id = make_group(docs_app)
    other = make_group(docs_app, "Khác")
    upload(docs_app, group_id=group_id, access_role="lecturer")
    drain(docs_app)
    upload(
        docs_app,
        group_id=other,
        version="v2",
        content=b"Moi.",
        access_role="student",
        effective_date=TODAY,
    )
    with docs_app.connect() as conn:
        row = conn.execute("SELECT group_id, access_role FROM documents").fetchone()
    assert row == (group_id, "lecturer")


def test_queue_order_and_positions(docs_app: DocsApp) -> None:
    group_id = make_group(docs_app)
    jobs = [
        upload(
            docs_app,
            group_id=group_id,
            doc_id=f"doc-{index}",
            content=f"Noi dung {index}".encode(),
        ).json()
        for index in range(3)
    ]
    assert [job["queue_position"] for job in jobs] == [1, 2, 3]
    assert docs_app.worker.run_once()
    states = [
        docs_app.client.get(f"/documents/jobs/{job['job_id']}", headers=docs_app.headers).json()
        for job in jobs
    ]
    assert [s["status"] for s in states] == ["ready", "queued", "queued"]
    assert [s["queue_position"] for s in states] == [None, 1, 2]


def test_failed_job_keeps_published_version_and_can_retry(docs_app: DocsApp) -> None:
    group_id = make_group(docs_app)
    upload(docs_app, group_id=group_id)
    drain(docs_app)
    broken = upload(
        docs_app,
        group_id=group_id,
        version="v2",
        content=b"CORRUPT",
        effective_date=TODAY,
    ).json()
    drain(docs_app)
    job = docs_app.client.get(
        f"/documents/jobs/{broken['job_id']}", headers=docs_app.headers
    ).json()
    assert job["status"] == "failed" and job["error"]["code"] == "parse_failed"
    with docs_app.connect() as conn:
        statuses = {
            str(row[0]): str(row[1])
            for row in conn.execute(
                "SELECT version, publish_status FROM document_versions"
            ).fetchall()
        }
        assert conn.execute(
            "SELECT count(*) FROM document_chunks c JOIN document_versions v USING (version_id)"
            " WHERE v.version = 'v2'"
        ).fetchone() == (0,)
    assert statuses == {"v1": "published", "v2": "pending"}
    docs = docs_app.client.get("/documents", headers=docs_app.headers).json()
    assert docs["items"][0]["current_version"]["version"] == "v1"

    different = upload(
        docs_app, group_id=group_id, version="v2", content=b"Da sua.", effective_date=TODAY
    )
    assert different.json()["code"] == "version_conflict"
    # Cùng tệp thì được thử lại trên đúng tác vụ cũ (không đổi hash).
    retry = upload(
        docs_app, group_id=group_id, version="v2", content=b"CORRUPT", effective_date=TODAY
    )
    assert retry.status_code == 202, retry.text
    assert retry.json()["job_id"] == broken["job_id"]
    drain(docs_app)
    again = docs_app.client.get(
        f"/documents/jobs/{broken['job_id']}", headers=docs_app.headers
    ).json()
    assert again["status"] == "failed" and again["error"]["code"] == "parse_failed"
    stats = docs_app.client.get("/admin/stats", headers=docs_app.headers).json()
    assert sum(day["ingestion_errors"] for day in stats["daily"]["items"]) == 2


def test_index_failure_does_not_publish(docs_app: DocsApp) -> None:
    group_id = make_group(docs_app)
    docs_app.indexer.fail = True
    job = upload(docs_app, group_id=group_id).json()
    drain(docs_app)
    state = docs_app.client.get(f"/documents/jobs/{job['job_id']}", headers=docs_app.headers).json()
    assert state["status"] == "failed" and state["error"]["code"] == "index_failed"
    with docs_app.connect() as conn:
        assert conn.execute(
            "SELECT publish_status, file_path FROM document_versions"
        ).fetchone() == ("pending", None)


def test_recovery_requeues_processing_with_same_job_and_no_duplicates(docs_app: DocsApp) -> None:
    group_id = make_group(docs_app)
    job = upload(docs_app, group_id=group_id).json()
    # Giả lập sập giữa chừng: đã claim, đã ghi chunk, chưa công bố.
    with docs_app.connect() as conn:
        conn.execute("UPDATE ingestion_jobs SET status = 'processing', started_at = now()")
        version_id = conn.execute("SELECT version_id FROM document_versions").fetchone()[0]  # type: ignore[index]
        conn.execute(
            "INSERT INTO document_chunks (chunk_id, version_id, chunk_index, text, token_count)"
            " VALUES (%s, %s, 0, 'dang do', 1)",
            (stable_chunk_id(str(version_id), 0), version_id),
        )
    docs_app.worker.recover()
    state = docs_app.client.get(f"/documents/jobs/{job['job_id']}", headers=docs_app.headers).json()
    assert state["status"] == "queued"
    drain(docs_app)
    with docs_app.connect() as conn:
        assert conn.execute("SELECT count(*) FROM document_chunks").fetchone() == (2,)
        assert conn.execute("SELECT count(*) FROM ingestion_jobs").fetchone() == (1,)
    assert len(docs_app.indexer.vectors[str(version_id)]) == 2
    final = docs_app.client.get(f"/documents/jobs/{job['job_id']}", headers=docs_app.headers).json()
    assert final["status"] == "ready" and final["job_id"] == job["job_id"]


def test_recovery_marks_job_failed_when_temp_file_lost(docs_app: DocsApp) -> None:
    group_id = make_group(docs_app)
    job = upload(docs_app, group_id=group_id).json()
    for path in docs_app.settings_temp.glob("*"):
        path.unlink()
    docs_app.worker.recover()
    state = docs_app.client.get(f"/documents/jobs/{job['job_id']}", headers=docs_app.headers).json()
    assert state["status"] == "failed" and state["error"]["code"] == "source_missing"


def test_pending_cleanup_runs_on_recovery(docs_app: DocsApp) -> None:
    group_id = make_group(docs_app)
    upload(docs_app, group_id=group_id)
    drain(docs_app)
    with docs_app.connect() as conn:
        version_id, file_path = conn.execute(
            "SELECT version_id, file_path FROM document_versions"
        ).fetchone()  # type: ignore[misc]
        # Giả lập sập sau commit xóa, trước khi dọn.
        conn.execute("DELETE FROM documents")
        conn.execute(
            "INSERT INTO document_cleanup (doc_id, version_ids, file_paths)"
            " VALUES ('quy-che-dao-tao', %s, %s)",
            ([version_id], [file_path]),
        )
    docs_app.worker.recover()
    assert str(version_id) not in docs_app.indexer.vectors
    assert not (docs_app.settings_uploads / str(file_path)).exists()
    with docs_app.connect() as conn:
        assert conn.execute("SELECT count(*) FROM document_cleanup").fetchone() == (0,)


def test_public_interface_for_retrieval_and_files(docs_app: DocsApp) -> None:
    group_id = make_group(docs_app)
    upload(docs_app, group_id=group_id, access_role="lecturer")
    upload(
        docs_app,
        group_id=group_id,
        doc_id="rieng-k22",
        content=b"Rieng K22.",
        cohorts=["K2022"],
        effective_date=TODAY - timedelta(days=3),
    )
    drain(docs_app)
    with docs_app.connect() as conn:
        student = eligible_version_ids(conn, role="student", cohort="K2022")
        lecturer = eligible_version_ids(conn, role="lecturer", cohort=None)
        other = eligible_version_ids(conn, role="student", cohort="K2023")
        admin = eligible_version_ids(conn, role="admin", cohort=None)
        assert len(student) == 1 and len(lecturer) == 1 and other == [] and len(admin) == 1
        texts = [chunk.text for chunk in read_chunks(conn, student + lecturer)]
        assert texts == ["Rieng K22.", "Doan mot.", "Doan hai."] or sorted(texts) == sorted(
            ["Rieng K22.", "Doan mot.", "Doan hai."]
        )
        payload = read_chunks(conn, lecturer)[0].as_payload()
        assert payload["doc_id"] == "quy-che-dao-tao" and payload["access_role"] == "lecturer"
        row = conn.execute(
            "SELECT file_path FROM document_versions WHERE doc_id = 'quy-che-dao-tao'"
        ).fetchone()
        assert row is not None
        path = str(row[0])
        assert can_open_file(conn, file_path=path, role="lecturer")
        assert not can_open_file(conn, file_path=path, role="student")
        assert not can_open_file(conn, file_path="khong/co.txt", role="admin")
