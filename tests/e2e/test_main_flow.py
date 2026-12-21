"""Luồng chính end-to-end qua API: admin → nạp tài liệu → sinh viên/giảng viên hỏi → thống kê.

Mỗi bước cần một nhân vật có quyền khác nhau nên gom thành một kịch bản liền mạch.
REQUIREMENTS §1, §2, §3, §7; SECURITY §1, §2.
"""

from __future__ import annotations

import re

import pytest
from app.accounts.bootstrap import create_first_admin
from helpers import (
    ADMIN_EMAIL,
    ADMIN_PASSWORD,
    ADMIN_TEMP_PASSWORD,
    CHAM_DIEM,
    HOC_PHI,
    Q_GRADING,
    Q_GRADUATE,
    Q_TUITION,
    QUY_CHE_2026,
    E2EApp,
    Env,
    citations_of,
)

pytestmark = pytest.mark.e2e


def test_admin_phai_doi_mat_khau_tam_truoc_khi_dung_api(env: Env) -> None:
    """SECURITY §1: tài khoản mới chỉ được đổi mật khẩu và đăng xuất."""
    app = env.start(bootstrap=False)
    create_first_admin(
        env.dsn, email=ADMIN_EMAIL, full_name="Quản trị", temporary_password=ADMIN_TEMP_PASSWORD
    )
    login = app.login(ADMIN_EMAIL, ADMIN_TEMP_PASSWORD)
    assert login.status_code == 200
    assert login.json()["is_change_pass"] is False
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    blocked = app.client.get("/users", headers=headers)
    assert blocked.status_code == 403
    assert blocked.json()["code"] == "password_change_required"
    assert app.client.get("/admin/stats", headers=headers).status_code == 403

    changed = app.client.post(
        "/auth/password/change",
        json={"current_password": ADMIN_TEMP_PASSWORD, "new_password": ADMIN_PASSWORD},
        headers=headers,
    )
    assert changed.status_code == 204
    # đổi mật khẩu thu hồi mọi phiên cũ
    assert app.client.get("/users", headers=headers).status_code == 401
    assert app.login(ADMIN_EMAIL, ADMIN_TEMP_PASSWORD).status_code == 401
    again = app.login(ADMIN_EMAIL, ADMIN_PASSWORD)
    assert again.status_code == 200
    ok = app.client.get(
        "/users", headers={"Authorization": f"Bearer {again.json()['access_token']}"}
    )
    assert ok.status_code == 200


def test_luong_chinh_nap_hoi_dap_thong_ke(app: E2EApp, env: Env) -> None:
    group = app.make_group("Quy chế và học phí")
    student = app.provision("sinhvien.e2e@example.com", "student", "K2022")
    lecturer = app.provision("giangvien.e2e@example.com", "lecturer")

    # tài khoản chưa đổi mật khẩu không hỏi được: kiểm ở test riêng, ở đây kiểm quyền Admin
    forbidden = app.client.post("/document-groups", json={"name": "x"}, headers=student.headers)
    assert forbidden.status_code == 403
    assert forbidden.json()["code"] == "forbidden"
    assert app.anon.get("/documents").status_code == 401

    # --- nạp ba tài liệu: hai cho sinh viên, một chỉ giảng viên ---
    jobs = {}
    for sample in (QUY_CHE_2026, HOC_PHI, CHAM_DIEM):
        response = app.upload(sample, group)
        assert response.status_code == 202, response.text
        jobs[sample.key] = response.json()["job_id"]
    queued = app.job(jobs[HOC_PHI.key])
    assert queued["status"] == "queued"
    assert app.drain() == 3
    ready = {key: app.job(job_id) for key, job_id in jobs.items()}
    assert all(item["status"] == "ready" for item in ready.values())
    assert all(item["chunk_count"] > 0 for item in ready.values())
    chunk_total = sum(int(item["chunk_count"]) for item in ready.values())

    # --- sinh viên hỏi: có câu trả lời, trích dẫn đúng bản K2022 ---
    env.models.keywords = ("145 tín chỉ",)
    answered = app.ask(student, Q_GRADUATE).json()
    assert answered["status"] == "answered"
    assert "145" in answered["answer"]
    citations = citations_of(answered)
    assert citations
    assert {c["doc_id"] for c in citations} == {QUY_CHE_2026.doc_id}
    assert {c["version"] for c in citations} == {QUY_CHE_2026.version}
    numbers = {int(n) for n in re.findall(r"\[(\d+)\]", answered["answer"])}
    assert numbers == set(range(1, len(citations) + 1))
    assert all(c["excerpt"] and c["title"] == QUY_CHE_2026.title for c in citations)
    assert set(env.models.calls) == {"planner", "generator", "validator"}
    assert env.models.calls["generator"] == 1 and env.models.calls["validator"] == 1

    # --- mở tệp nguồn từ file_url ---
    file_url = citations[0]["file_url"]
    opened = app.client.get(file_url, headers=student.headers)
    assert opened.status_code == 200
    assert opened.content == QUY_CHE_2026.path.read_bytes()
    assert opened.headers["content-disposition"].startswith("inline")
    assert opened.headers["cache-control"] == "private, no-store"
    assert opened.headers["x-content-type-options"] == "nosniff"
    assert app.anon.get(file_url).status_code == 401

    # --- học phí: bảng giá theo ngành ---
    env.models.keywords = ("Công nghệ thông tin; Khóa: K2022",)
    fee = app.ask(student, Q_TUITION).json()
    assert fee["status"] == "answered"
    assert "1.200.000" in fee["answer"]
    assert {c["doc_id"] for c in citations_of(fee)} == {HOC_PHI.doc_id}

    # --- giảng viên thấy tài liệu giảng viên, sinh viên thì không ---
    env.models.keywords = ("10 ngày làm việc",)
    lecturer_answer = app.ask(lecturer, Q_GRADING).json()
    assert lecturer_answer["status"] == "answered"
    assert {c["doc_id"] for c in citations_of(lecturer_answer)} == {CHAM_DIEM.doc_id}
    lecturer_url = citations_of(lecturer_answer)[0]["file_url"]
    assert app.client.get(lecturer_url, headers=lecturer.headers).status_code == 200
    denied = app.client.get(lecturer_url, headers=student.headers)
    assert denied.status_code == 404
    assert denied.json()["code"] == "not_found"

    # sinh viên hỏi cùng chủ đề: mô hình không được nhận đoạn nào của tài liệu giảng viên
    env.models.keywords = ("tín chỉ",)
    env.models.prompts.clear()
    student_view = app.ask(student, Q_GRADING).json()
    assert CHAM_DIEM.title not in str(student_view)
    assert CHAM_DIEM.path.name not in str(student_view)
    assert CHAM_DIEM.doc_id not in str(student_view)
    assert "10 ngày làm việc" not in env.models.prompt_text
    assert CHAM_DIEM.title not in env.models.prompt_text

    # --- phản hồi, lịch sử ---
    answer_id = answered["answer_id"]
    feedback = app.client.put(
        f"/chat/answers/{answer_id}/feedback",
        json={"rating": "helpful", "reason": "Rõ ràng"},
        headers=student.headers,
    )
    assert feedback.status_code == 204
    listing = app.client.get("/chat/sessions", headers=student.headers).json()
    assert listing["total"] == 3
    reopened = app.client.get(
        f"/chat/sessions/{answered['session_id']}", headers=student.headers
    ).json()
    assert [m["role"] for m in reopened["messages"]] == ["user", "assistant"]
    assert reopened["messages"][1]["answer_id"] == answer_id
    assert reopened["messages"][1]["citations"] == citations

    # --- thống kê khớp với việc vừa làm ---
    stats = app.stats()
    today = app.today_stats()
    assert today == {"questions": 4, "ingestions": 3, "ingestion_errors": 0}
    assert stats["daily"]["totals"] == today
    assert stats["accounts"]["total"] == 3
    assert stats["accounts"]["by_role"] == {"admin": 1, "lecturer": 1, "student": 1}
    docs = stats["documents"]
    assert docs["total"] == 3
    assert docs["chunks"] == chunk_total
    assert docs["by_format"] == {"pdf": 0, "docx": 0, "txt": 3}
    assert env.indexer.dense.count() == chunk_total
