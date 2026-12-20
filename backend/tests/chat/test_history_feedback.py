"""Lịch sử phiên, feedback, giới hạn lượt hỏi và bộ đếm thống kê."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path

import pytest

from app.core.timestamps import utc_now
from tests.chat.conftest import ChatApp, build_chat_app
from tests.chat.fakes import accepted, chunk, clarify_plan, errored, found, plan_of
from tests.chat.shapes import assert_same_shape, example_body


@pytest.fixture
def tight_app(schema_dsn: str, tmp_path: Path) -> Iterator[ChatApp]:
    yield from build_chat_app(
        schema_dsn, tmp_path, chat_rate_limit_per_minute=2, chat_daily_quota=1000
    )


@pytest.fixture
def quota_app(schema_dsn: str, tmp_path: Path) -> Iterator[ChatApp]:
    yield from build_chat_app(
        schema_dsn, tmp_path, chat_rate_limit_per_minute=1000, chat_daily_quota=2
    )


# ---- phiên -------------------------------------------------------------


def test_session_history_matches_contract(chat_app: ChatApp) -> None:
    _, first = chat_app.ask("Điều kiện tốt nghiệp?")
    chat_app.validator.results = [accepted("chk_1")]
    chat_app.planner.behaviour = lambda q: plan_of(q, in_scope=False)
    chat_app.ask("Thời tiết?", session_id=str(first["session_id"]))
    response = chat_app.client.get(
        f"/chat/sessions/{first['session_id']}", headers=chat_app.headers["student"]
    )
    assert response.status_code == 200
    body = response.json()
    assert [m["role"] for m in body["messages"]] == ["user", "assistant", "user", "assistant"]
    assert body["messages"][1]["answer_id"] == first["answer_id"]
    assert body["messages"][3]["status"] == "refused"
    assert body["title"] == "Điều kiện tốt nghiệp?"
    expected = example_body("sessions_get", "success")
    assert_same_shape(body["messages"][0], expected["messages"][0])
    assert_same_shape(body["messages"][1], expected["messages"][1])
    assert_same_shape(body["messages"][3], expected["messages"][3])
    assert set(body) - {"messages"} == set(expected) - {"messages"} - set()


def test_other_account_cannot_read_or_extend_a_session(chat_app: ChatApp) -> None:
    _, first = chat_app.ask("Điều kiện tốt nghiệp?")
    read = chat_app.client.get(
        f"/chat/sessions/{first['session_id']}", headers=chat_app.headers["other"]
    )
    assert read.status_code == 404
    assert read.json()["code"] == "session_not_found"
    calls_before = chat_app.model_calls()
    extend_status, extend = chat_app.ask(
        "Hỏi tiếp", who="other", session_id=str(first["session_id"])
    )
    assert extend_status == 404 and extend["code"] == "session_not_found"
    assert chat_app.model_calls() == calls_before


def test_session_list_newest_first_with_counts(chat_app: ChatApp) -> None:
    _, a = chat_app.ask("Câu hỏi thứ nhất")
    _, b = chat_app.ask("Câu hỏi thứ hai")
    chat_app.ask("Hỏi tiếp phiên một", session_id=str(a["session_id"]))
    chat_app.ask("Người khác hỏi", who="other")
    response = chat_app.client.get("/chat/sessions", headers=chat_app.headers["student"])
    body = response.json()
    assert body["total"] == 2
    assert [i["session_id"] for i in body["items"]] == [a["session_id"], b["session_id"]]
    assert [i["message_count"] for i in body["items"]] == [4, 2]
    assert_same_shape(body, example_body("sessions_list", "success"))


def test_session_search_escapes_like_wildcards(chat_app: ChatApp) -> None:
    chat_app.ask("Học phí 100% tín chỉ")
    chat_app.ask("Học phí 100 tín chỉ")
    chat_app.ask("Tên_tệp mẫu")
    chat_app.ask("Tên-tệp mẫu")

    def search(q: str) -> list[str]:
        r = chat_app.client.get(
            "/chat/sessions", params={"q": q}, headers=chat_app.headers["student"]
        )
        assert r.status_code == 200
        return [i["title"] for i in r.json()["items"]]

    assert search("%") == ["Học phí 100% tín chỉ"]
    assert search("_") == ["Tên_tệp mẫu"]
    assert search("HỌC PHÍ") != []
    empty = chat_app.client.get(
        "/chat/sessions", params={"q": "không-có-gì"}, headers=chat_app.headers["student"]
    )
    assert empty.json() == {"items": [], "total": 0, "request_id": empty.json()["request_id"]}


def test_session_search_too_long_is_422(chat_app: ChatApp) -> None:
    response = chat_app.client.get(
        "/chat/sessions", params={"q": "x" * 101}, headers=chat_app.headers["student"]
    )
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_input"
    assert_same_shape(response.json(), example_body("sessions_list", "invalid_input"))


def test_reopening_a_session_hides_file_url_without_access(chat_app: ChatApp) -> None:
    _, first = chat_app.ask("Điều kiện tốt nghiệp?")
    chat_app.sources.denied.add("/uploads/chk_1.pdf")
    response = chat_app.client.get(
        f"/chat/sessions/{first['session_id']}", headers=chat_app.headers["student"]
    )
    citation = response.json()["messages"][1]["citations"][0]
    assert "file_url" not in citation
    assert citation["excerpt"] == "Trích đoạn chk_1."


def test_history_stores_pii_filtered_question(chat_app: ChatApp) -> None:
    _, first = chat_app.ask("Em là a@b.vn, SĐT 0912345678, hỏi về học bổng")
    response = chat_app.client.get(
        f"/chat/sessions/{first['session_id']}", headers=chat_app.headers["student"]
    )
    text = response.text
    assert "a@b.vn" not in text and "0912345678" not in text
    assert "[EMAIL]" in text
    assert "a@b.vn" not in chat_app.planner.calls[0]["question"]


def test_clarification_turn_is_recorded_in_history(chat_app: ChatApp) -> None:
    chat_app.planner.behaviour = lambda q: clarify_plan()
    _, first = chat_app.ask("Quy chế tốt nghiệp?")
    response = chat_app.client.get(
        f"/chat/sessions/{first['session_id']}", headers=chat_app.headers["student"]
    )
    messages = response.json()["messages"]
    assert [m["role"] for m in messages] == ["user", "assistant"]
    assert messages[1]["status"] == "clarification_required"


def test_purge_removes_sessions_older_than_retention(chat_app: ChatApp) -> None:
    _, old = chat_app.ask("Phiên cũ")
    _, fresh = chat_app.ask("Phiên mới")
    with chat_app.connect() as connection:
        connection.execute(
            "UPDATE chat_sessions SET updated_at = %s WHERE session_id = %s",
            (utc_now() - timedelta(days=91), old["session_id"]),
        )
        removed = chat_app.service.sessions.purge_expired(connection, utc_now())
        left = connection.execute("SELECT session_id FROM chat_sessions").fetchall()
        messages = connection.execute(
            "SELECT count(*) FROM chat_messages WHERE session_id = %s", (old["session_id"],)
        ).fetchone()
    assert removed == 1
    assert left == [(fresh["session_id"],)]
    assert messages == (0,)
    gone = chat_app.client.get(
        f"/chat/sessions/{old['session_id']}", headers=chat_app.headers["student"]
    )
    assert gone.status_code == 404


def test_history_write_failure_still_returns_the_answer(chat_app: ChatApp) -> None:
    with chat_app.connect() as connection:
        connection.execute("ALTER TABLE chat_messages RENAME TO chat_messages_x")
    status, body = chat_app.ask("Điều kiện tốt nghiệp?")
    assert status == 200 and body["status"] == "answered"


# ---- feedback ----------------------------------------------------------


def _feedback(app: ChatApp, answer_id: str, body: dict[str, object], who: str = "student"):  # type: ignore[no-untyped-def]
    return app.client.put(
        f"/chat/answers/{answer_id}/feedback", json=body, headers=app.headers[who]
    )


def test_feedback_is_idempotent_and_stores_sources(chat_app: ChatApp) -> None:
    _, answer = chat_app.ask("Điều kiện tốt nghiệp?")
    answer_id = str(answer["answer_id"])
    first = _feedback(chat_app, answer_id, {"rating": "helpful", "reason": "Đúng quy chế."})
    assert first.status_code == 204 and first.content == b""
    second = _feedback(
        chat_app, answer_id, {"rating": "not_helpful", "reason": "Liên hệ a@b.vn nhé"}
    )
    assert second.status_code == 204
    with chat_app.connect() as connection:
        rows = connection.execute(
            "SELECT rating, reason, sources, model FROM chat_feedback WHERE answer_id = %s",
            (answer_id,),
        ).fetchall()
    assert len(rows) == 1
    rating, reason, sources, model = rows[0]
    assert rating == "not_helpful"
    assert "a@b.vn" not in str(reason) and "[EMAIL]" in str(reason)
    assert model == "fake-model"
    assert sources == [{"chunk_id": "chk_1", "doc_id": "doc_chk_1", "version": "2026.1"}]


def test_feedback_without_reason_is_accepted(chat_app: ChatApp) -> None:
    _, answer = chat_app.ask("Điều kiện tốt nghiệp?")
    assert _feedback(chat_app, str(answer["answer_id"]), {"rating": "helpful"}).status_code == 204


def test_feedback_of_other_account_or_unknown_answer_is_404(chat_app: ChatApp) -> None:
    _, answer = chat_app.ask("Điều kiện tốt nghiệp?")
    for who, answer_id in (("other", str(answer["answer_id"])), ("student", "ans_khong_co")):
        response = _feedback(chat_app, answer_id, {"rating": "helpful"}, who)
        assert response.status_code == 404
        assert response.json()["code"] == "not_found"
        assert_same_shape(response.json(), example_body("feedback", "answer_not_found"))
    with chat_app.connect() as connection:
        assert connection.execute("SELECT count(*) FROM chat_feedback").fetchone() == (0,)


@pytest.mark.parametrize(
    "body",
    [
        {"rating": "great"},
        {},
        {"rating": 1},
        {"rating": "helpful", "reason": 5},
        {"rating": "helpful", "reason": "x" * 501},
    ],
)
def test_feedback_invalid_input_is_422(chat_app: ChatApp, body: dict[str, object]) -> None:
    _, answer = chat_app.ask("Điều kiện tốt nghiệp?")
    response = _feedback(chat_app, str(answer["answer_id"]), body)
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_input"


def test_feedback_requires_authentication(chat_app: ChatApp) -> None:
    response = chat_app.client.put("/chat/answers/ans_x/feedback", json={"rating": "helpful"})
    assert response.status_code == 401


# ---- giới hạn ----------------------------------------------------------


def test_rate_limit_returns_429_with_retry_after_and_no_model_call(tight_app: ChatApp) -> None:
    for _ in range(2):
        assert tight_app.ask("Điều kiện tốt nghiệp?")[0] == 200
    calls_before = tight_app.model_calls()
    response = tight_app.client.post(
        "/chat", json={"question": "Điều kiện tốt nghiệp?"}, headers=tight_app.headers["student"]
    )
    assert response.status_code == 429
    assert response.json()["code"] == "rate_limited"
    assert int(response.headers["Retry-After"]) >= 1
    assert_same_shape(response.json(), example_body("post", "rate_limited"))
    assert tight_app.model_calls() == calls_before


def test_daily_quota_returns_429_with_retry_after_and_no_model_call(quota_app: ChatApp) -> None:
    for _ in range(2):
        assert quota_app.ask("Điều kiện tốt nghiệp?")[0] == 200
    calls_before = quota_app.model_calls()
    response = quota_app.client.post(
        "/chat", json={"question": "Điều kiện tốt nghiệp?"}, headers=quota_app.headers["student"]
    )
    assert response.status_code == 429
    assert response.json()["code"] == "rate_limited"
    assert int(response.headers["Retry-After"]) >= 1
    assert quota_app.model_calls() == calls_before
    other = quota_app.ask("Điều kiện tốt nghiệp?", who="other")
    assert other[0] == 200


# ---- bộ đếm ------------------------------------------------------------


def _questions_total(app: ChatApp) -> int:
    response = app.client.get("/admin/stats", headers=app.headers["admin"])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["collectors"]["questions"]["status"] == "registered"
    return int(body["daily"]["totals"]["questions"])


def test_question_counter_counts_every_accepted_turn(chat_app: ChatApp) -> None:
    assert _questions_total(chat_app) == 0
    chat_app.ask("Điều kiện tốt nghiệp?")
    assert _questions_total(chat_app) == 1
    chat_app.planner.behaviour = lambda q: plan_of(q, in_scope=False)
    chat_app.ask("Thời tiết?")
    chat_app.planner.behaviour = lambda q: clarify_plan()
    chat_app.ask("Quy chế?")
    assert _questions_total(chat_app) == 3


def test_question_counter_ignores_rejected_requests(chat_app: ChatApp) -> None:
    chat_app.client.post("/chat", json={"question": ""}, headers=chat_app.headers["student"])
    chat_app.ask("Câu hỏi", who="other", session_id="ses_khong_co")
    chat_app.validator.results = [errored()]
    chat_app.ask("Điều kiện tốt nghiệp?")
    assert _questions_total(chat_app) == 0


def test_multi_intent_counts_one_question(chat_app: ChatApp) -> None:
    chat_app.planner.behaviour = lambda q: plan_of("a", "b", "c")
    chat_app.retriever.behaviour = lambda q, s: found(q, chunk("chk_1"))
    chat_app.ask("Ba ý trong một câu")
    assert _questions_total(chat_app) == 1
