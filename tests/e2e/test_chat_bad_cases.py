"""Hỏi đáp: phiên của người khác, dữ liệu cá nhân, giới hạn tần suất, quota, lỗi dịch vụ, quá hạn.

REQUIREMENTS §2, §3, §7; SECURITY §1, §3, §4.
"""

from __future__ import annotations

import logging

import pytest
from helpers import Q_GRADUATE, QUY_CHE_2026, E2EApp, Env

pytestmark = pytest.mark.e2e

# Dữ liệu cá nhân giả lập, chỉ dùng cho kiểm thử.
EMAIL = "nguyen.van.a.pii@example.com"
CCCD = "001201000001"
STUDENT_ID = "B21DCCN001"
PHONE = "0900000001"
PII_QUESTION = (
    f"Tôi là {STUDENT_ID}, email {EMAIL}, số điện thoại {PHONE}, CCCD {CCCD}. "
    "Điều kiện tốt nghiệp cần bao nhiêu tín chỉ?"
)
PII_VALUES = (EMAIL, CCCD, STUDENT_ID, PHONE)


def _setup(app: E2EApp, env: Env, email: str = "sv@example.com"):
    group = app.make_group()
    app.ingest(QUY_CHE_2026, group)
    env.models.keywords = ("145 tín chỉ",)
    return app.provision(email, "student", "K2022")


def test_khong_doc_duoc_phien_hoac_phan_hoi_cua_nguoi_khac(app: E2EApp, env: Env) -> None:
    owner = _setup(app, env, "chu@example.com")
    other = app.provision("nguoi-khac@example.com", "student", "K2022")
    answered = app.ask(owner, Q_GRADUATE).json()
    session_id, answer_id = answered["session_id"], answered["answer_id"]

    stolen = app.client.get(f"/chat/sessions/{session_id}", headers=other.headers)
    assert stolen.status_code == 404
    assert stolen.json()["code"] == "session_not_found"
    assert app.client.get("/chat/sessions", headers=other.headers).json()["total"] == 0

    calls_before = env.models.total_calls
    cont = app.ask(other, Q_GRADUATE, session_id=session_id, expect=404)
    assert cont.json()["code"] == "session_not_found"
    assert env.models.total_calls == calls_before  # bị chặn trước khi gọi mô hình
    assert app.sql("SELECT count(*) FROM chat_messages WHERE session_id = %s", (session_id,)) == [
        (2,)
    ]

    feedback = app.client.put(
        f"/chat/answers/{answer_id}/feedback",
        json={"rating": "helpful"},
        headers=other.headers,
    )
    assert feedback.status_code == 404
    assert feedback.json()["code"] == "not_found"
    assert app.sql("SELECT count(*) FROM chat_feedback") == [(0,)]

    bad = app.client.put(
        f"/chat/answers/{answer_id}/feedback",
        json={"rating": "tuyet_voi"},
        headers=owner.headers,
    )
    assert bad.status_code == 422
    assert bad.json()["code"] == "invalid_input"
    assert app.anon.get(f"/chat/sessions/{session_id}").status_code == 401
    # chủ phiên vẫn đọc được bình thường
    assert app.client.get(f"/chat/sessions/{session_id}", headers=owner.headers).status_code == 200


def test_du_lieu_ca_nhan_trong_cau_hoi_khong_toi_mo_hinh_lich_su_nhat_ky(
    app: E2EApp, env: Env, caplog: pytest.LogCaptureFixture
) -> None:
    student = _setup(app, env)
    caplog.set_level(logging.DEBUG)
    env.models.prompts.clear()

    response = app.ask(student, PII_QUESTION)
    body = response.json()
    assert body["status"] == "answered"
    feedback = app.client.put(
        f"/chat/answers/{body['answer_id']}/feedback",
        json={"rating": "not_helpful", "reason": f"Gọi {PHONE} hoặc mail {EMAIL} giúp tôi"},
        headers=student.headers,
    )
    assert feedback.status_code == 204

    assert env.models.prompts, "mô hình phải được gọi để kiểm tra lọc dữ liệu cá nhân"
    session = app.client.get(f"/chat/sessions/{body['session_id']}", headers=student.headers)
    listing = app.client.get("/chat/sessions", headers=student.headers)
    stored = app.sql("SELECT content FROM chat_messages")
    stored_feedback = app.sql("SELECT reason FROM chat_feedback")
    stored_titles = app.sql("SELECT title FROM chat_sessions")
    haystacks = {
        "prompt": env.models.prompt_text,
        "phản hồi chat": response.text,
        "lịch sử": session.text,
        "danh sách phiên": listing.text,
        "chat_messages": str(stored),
        "chat_feedback": str(stored_feedback),
        "chat_sessions": str(stored_titles),
        "nhật ký": caplog.text,
        "nhật ký quản trị": str(app.sql("SELECT detail::text FROM admin_audit_log")),
    }
    for where, text in haystacks.items():
        for value in PII_VALUES:
            assert value not in text, f"{value[:3]}… lọt vào {where}"
    # phần còn lại của câu hỏi vẫn được xử lý
    assert "tín chỉ" in str(stored)


def test_vuot_gioi_han_tan_suat_chat_tra_429_truoc_khi_goi_mo_hinh(env: Env) -> None:
    app = env.start(chat_rate_limit_per_minute=2)
    student = _setup(app, env)
    for _ in range(2):
        app.ask(student, Q_GRADUATE)
    calls = env.models.total_calls
    usage = app.sql("SELECT request_count FROM chat_daily_usage")

    blocked = app.ask(student, Q_GRADUATE, expect=429)
    assert blocked.json()["code"] == "rate_limited"
    assert set(blocked.json()) == {"code", "message", "request_id"}
    assert int(blocked.headers["Retry-After"]) >= 1
    assert env.models.total_calls == calls
    assert app.sql("SELECT request_count FROM chat_daily_usage") == usage
    assert app.today_stats()["questions"] == 2


def test_vuot_quota_ngay_tra_429_va_khong_goi_mo_hinh(env: Env) -> None:
    app = env.start(chat_daily_quota=1)
    student = _setup(app, env)
    other = app.provision("quota-khac@example.com", "student", "K2022")
    app.ask(student, Q_GRADUATE)
    calls = env.models.total_calls

    blocked = app.ask(student, Q_GRADUATE, expect=429)
    assert blocked.json()["code"] == "rate_limited"
    assert int(blocked.headers["Retry-After"]) >= 1
    assert env.models.total_calls == calls
    assert app.sql(
        "SELECT request_count FROM chat_daily_usage WHERE user_id = %s", (student.user_id,)
    ) == [(1,)]
    # quota tính riêng từng tài khoản
    assert app.ask(other, Q_GRADUATE).json()["status"] == "answered"
    assert app.today_stats()["questions"] == 2


def test_loi_validator_tra_503_khong_ro_ri_ban_nhap_va_khong_luu_cau_tra_loi(
    app: E2EApp, env: Env
) -> None:
    student = _setup(app, env)
    env.models.validator_error = True
    failed = app.ask(student, Q_GRADUATE, expect=503)
    assert failed.json()["code"] == "service_unavailable"
    assert set(failed.json()) == {"code", "message", "request_id"}
    assert "145" not in failed.text  # bản nháp chưa được Validator chấp nhận
    assert app.sql("SELECT count(*) FROM chat_messages WHERE role = 'assistant'") == [(0,)]
    assert app.today_stats()["questions"] == 0

    env.models.validator_error = False
    assert app.ask(student, Q_GRADUATE).json()["status"] == "answered"


def test_qua_han_20_giay_tra_504(env: Env) -> None:
    app = env.start(chat_deadline_seconds=0.5)
    student = _setup(app, env)
    env.models.generator_delay = 3
    late = app.ask(student, Q_GRADUATE, expect=504)
    assert late.json()["code"] == "deadline_exceeded"
    assert set(late.json()) == {"code", "message", "request_id"}
    assert "145" not in late.text
    assert app.sql("SELECT count(*) FROM chat_messages WHERE role = 'assistant'") == [(0,)]
    assert app.today_stats()["questions"] == 0


@pytest.mark.xfail(
    strict=True,
    reason="F-1: CHECK.md:224,232 yêu cầu hoàn quota khi 503/504; code vẫn trừ (throttle.py:56)",
)
def test_quota_duoc_hoan_khi_tra_503(app: E2EApp, env: Env) -> None:
    student = _setup(app, env)
    env.models.validator_error = True
    app.ask(student, Q_GRADUATE, expect=503)
    assert app.sql(
        "SELECT coalesce(sum(request_count), 0) FROM chat_daily_usage WHERE user_id = %s",
        (student.user_id,),
    ) == [(0,)]


def test_quota_van_bi_tru_khi_503_theo_workflow_md(app: E2EApp, env: Env) -> None:
    """WORKFLOW.md:15 trừ quota trước pipeline; code không hoàn. Ghim hành vi hiện tại."""
    student = _setup(app, env)
    env.models.validator_error = True
    app.ask(student, Q_GRADUATE, expect=503)
    assert app.sql(
        "SELECT request_count FROM chat_daily_usage WHERE user_id = %s", (student.user_id,)
    ) == [(1,)]
