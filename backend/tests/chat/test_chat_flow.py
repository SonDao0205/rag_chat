"""Điều phối POST /chat với bản giả cho Planner, Retriever, Generator, Validator."""

from __future__ import annotations

import pytest

from app.chat.ports import PlannedQuery, PlannerOutput, PlanScope
from tests.chat.conftest import ChatApp
from tests.chat.fakes import (
    accepted,
    chunk,
    clarify_plan,
    errored,
    found,
    missing,
    plan_of,
    rejected,
)
from tests.chat.shapes import assert_same_shape, example_body


def test_answered_matches_contract(chat_app: ChatApp) -> None:
    status, body = chat_app.ask("Điều kiện tốt nghiệp của khóa 2022 là gì?")
    assert status == 200
    assert body["status"] == "answered"
    assert str(body["answer_id"]).startswith("ans_")
    assert str(body["session_id"]).startswith("ses_")
    assert_same_shape(body, example_body("post", "answered"))
    citation = body["citations"][0]  # type: ignore[index]
    assert citation["chunk_id"] == "chk_1"
    assert citation["file_url"] == "/uploads/chk_1.pdf"


def test_clarification_required_matches_contract(chat_app: ChatApp) -> None:
    chat_app.planner.behaviour = lambda q: clarify_plan()
    status, body = chat_app.ask("Quy chế tốt nghiệp?")
    assert status == 200
    assert body["status"] == "clarification_required"
    assert_same_shape(body, example_body("post", "clarification_required"))
    assert chat_app.retriever.calls == []
    assert chat_app.generator.calls == []


def test_refused_matches_contract_when_out_of_scope(chat_app: ChatApp) -> None:
    chat_app.planner.behaviour = lambda q: plan_of(q, in_scope=False)
    status, body = chat_app.ask("Hôm nay thời tiết thế nào?")
    assert status == 200
    assert body["status"] == "refused"
    assert body["message"] == "Câu hỏi nằm ngoài phạm vi tài liệu đã duyệt."
    assert_same_shape(body, example_body("post", "refused"))
    assert chat_app.retriever.calls == []


def test_document_number_question_is_passed_verbatim(chat_app: ChatApp) -> None:
    question = "Nội dung Quyết định 123/QĐ-HV về học bổng?"
    status, body = chat_app.ask(question)
    assert status == 200 and body["status"] == "answered"
    assert [c["query"] for c in chat_app.retriever.calls] == [question]


def test_multi_intent_retrieves_each_subquery(chat_app: ChatApp) -> None:
    chat_app.planner.behaviour = lambda q: plan_of("Điều kiện tốt nghiệp", "Chuẩn ngoại ngữ")
    chat_app.retriever.behaviour = lambda q, s: found(q, chunk("chk_a" if "tốt" in q else "chk_b"))
    chat_app.validator.results = [accepted("chk_a", "chk_b")]
    status, body = chat_app.ask("Điều kiện tốt nghiệp và chuẩn ngoại ngữ?")
    assert status == 200 and body["status"] == "answered"
    assert sorted(c["query"] for c in chat_app.retriever.calls) == [
        "Chuẩn ngoại ngữ",
        "Điều kiện tốt nghiệp",
    ]
    assert [c["chunk_id"] for c in body["citations"]] == ["chk_a", "chk_b"]  # type: ignore[index]
    assert len(chat_app.generator.calls[0]["evidence"]) == 2


def test_continue_with_clarification_id(chat_app: ChatApp) -> None:
    chat_app.planner.behaviour = lambda q: clarify_plan() if "\n" not in q else plan_of(q)
    _, first = chat_app.ask("Quy chế tốt nghiệp?")
    response = chat_app.client.post(
        "/chat",
        json={
            "clarification_id": first["clarification_id"],
            "supplement": "Khóa 2022",
            "session_id": first["session_id"],
        },
        headers=chat_app.headers["student"],
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "answered"
    assert body["session_id"] == first["session_id"]
    assert_same_shape(body, example_body("continue", "answered"))
    assert chat_app.planner.calls[-1]["question"] == "Quy chế tốt nghiệp?\nKhóa 2022"
    assert chat_app.clarifications.completed == [first["clarification_id"]]

    again = chat_app.client.post(
        "/chat",
        json={"clarification_id": first["clarification_id"], "supplement": "Khóa 2022"},
        headers=chat_app.headers["student"],
    )
    assert again.status_code == 404
    assert again.json()["code"] == "clarification_not_found"


def test_continue_of_another_account_is_not_found(chat_app: ChatApp) -> None:
    chat_app.planner.behaviour = lambda q: clarify_plan()
    _, first = chat_app.ask("Quy chế tốt nghiệp?")
    response = chat_app.client.post(
        "/chat",
        json={"clarification_id": first["clarification_id"], "supplement": "Khóa 2022"},
        headers=chat_app.headers["other"],
    )
    assert response.status_code == 404
    assert response.json()["code"] == "clarification_not_found"


def test_continue_claim_conflict_is_409(chat_app: ChatApp) -> None:
    chat_app.planner.behaviour = lambda q: clarify_plan()
    _, first = chat_app.ask("Quy chế tốt nghiệp?")
    chat_app.clarifications.tickets[str(first["clarification_id"])].state = "claimed"
    response = chat_app.client.post(
        "/chat",
        json={"clarification_id": first["clarification_id"], "supplement": "Khóa 2022"},
        headers=chat_app.headers["student"],
    )
    assert response.status_code == 409
    assert response.json()["code"] == "clarification_conflict"


def test_failed_continue_releases_the_claim(chat_app: ChatApp) -> None:
    chat_app.planner.behaviour = lambda q: clarify_plan() if "\n" not in q else plan_of(q)
    _, first = chat_app.ask("Quy chế tốt nghiệp?")
    chat_app.validator.results = [errored()]
    response = chat_app.client.post(
        "/chat",
        json={"clarification_id": first["clarification_id"], "supplement": "Khóa 2022"},
        headers=chat_app.headers["student"],
    )
    assert response.status_code == 503
    assert chat_app.clarifications.released == [first["clarification_id"]]


@pytest.mark.parametrize(
    ("who", "role", "cohort"),
    [("student", "student", "K2022"), ("lecturer", "lecturer", None), ("admin", "admin", None)],
)
def test_role_and_cohort_reach_planner_and_retriever(
    chat_app: ChatApp, who: str, role: str, cohort: str | None
) -> None:
    status, _ = chat_app.ask("Điều kiện tốt nghiệp?", who=who)
    assert status == 200
    assert chat_app.planner.calls[0]["role"] == role
    assert chat_app.planner.calls[0]["cohort"] == cohort
    assert chat_app.retriever.calls[0]["role"] == role
    assert chat_app.retriever.calls[0]["cohort"] == cohort


def test_query_cohort_from_plan_overrides_profile(chat_app: ChatApp) -> None:
    chat_app.planner.behaviour = lambda q: PlannerOutput(
        classification="single_intent",
        in_scope=True,
        queries=[PlannedQuery(query_id="q1", text=q, cohort="K2020")],
        scope=PlanScope(cohort="K2020", cohort_source="question"),
    )
    chat_app.ask("Điều kiện tốt nghiệp khóa 2020?")
    assert chat_app.retriever.calls[0]["cohort"] == "K2020"


def test_insufficient_evidence_refuses_after_one_supplemental_round(chat_app: ChatApp) -> None:
    chat_app.retriever.behaviour = lambda q, s: missing(q, supplemental=s)
    status, body = chat_app.ask("Học phí ngành mới?")
    assert status == 200 and body["status"] == "refused"
    assert body["message"] == "Tài liệu hiện có không nêu đủ căn cứ để trả lời câu hỏi này."
    assert [c["supplemental"] for c in chat_app.retriever.calls] == [False, True]
    assert chat_app.generator.calls == []
    assert_same_shape(body, example_body("post", "refused"))


def test_supplemental_round_can_recover_evidence(chat_app: ChatApp) -> None:
    chat_app.retriever.behaviour = lambda q, s: (
        found(q, chunk("chk_1"), supplemental=True) if s else missing(q)
    )
    status, body = chat_app.ask("Điều kiện tốt nghiệp?")
    assert status == 200 and body["status"] == "answered"
    assert [c["supplemental"] for c in chat_app.retriever.calls] == [False, True]


def test_planner_failure_falls_back_to_original_question(chat_app: ChatApp) -> None:
    chat_app.planner.error = RuntimeError("planner hỏng")
    question = "Điều kiện tốt nghiệp?"
    status, body = chat_app.ask(question)
    assert status == 200 and body["status"] == "answered"
    assert [c["query"] for c in chat_app.retriever.calls] == [question]


def test_invalid_plan_falls_back_to_original_question(chat_app: ChatApp) -> None:
    chat_app.planner.behaviour = lambda q: PlannerOutput(
        classification="multi_intent",
        in_scope=True,
        queries=[],
        scope=PlanScope(),
        plan_valid=False,
        repair_attempted=True,
        fallback_to_original=True,
    )
    question = "Quy trình chấm điểm?"
    status, _ = chat_app.ask(question)
    assert status == 200
    assert [c["query"] for c in chat_app.retriever.calls] == [question]


def test_validator_error_is_503_without_leaking_draft(chat_app: ChatApp) -> None:
    chat_app.validator.results = [errored()]
    response = chat_app.client.post(
        "/chat", json={"question": "Điều kiện tốt nghiệp?"}, headers=chat_app.headers["student"]
    )
    assert response.status_code == 503
    body = response.json()
    assert body["code"] == "service_unavailable"
    assert "Bản nháp" not in response.text
    assert_same_shape(body, example_body("post", "service_unavailable"))


def test_retriever_exception_is_503(chat_app: ChatApp) -> None:
    def boom(q: str, s: bool) -> object:
        raise RuntimeError("chỉ mục hỏng")

    chat_app.retriever.behaviour = boom  # type: ignore[assignment]
    response = chat_app.client.post(
        "/chat", json={"question": "Điều kiện tốt nghiệp?"}, headers=chat_app.headers["student"]
    )
    assert response.status_code == 503
    assert "chỉ mục" not in response.text


def test_rejected_draft_regenerates_exactly_once_with_hint(chat_app: ChatApp) -> None:
    chat_app.validator.results = [rejected("wrong_citation"), accepted("chk_1")]
    status, body = chat_app.ask("Điều kiện tốt nghiệp?")
    assert status == 200 and body["status"] == "answered"
    assert len(chat_app.generator.calls) == 2
    assert chat_app.generator.calls[0]["repair_hint"] is None
    assert chat_app.generator.calls[1]["repair_hint"] == "wrong_citation"
    assert body["answer"] == "Bản nháp số 2 [1]."


def test_rejected_twice_refuses_without_third_generation(chat_app: ChatApp) -> None:
    chat_app.validator.results = [rejected("wrong_citation")]
    status, body = chat_app.ask("Điều kiện tốt nghiệp?")
    assert status == 200 and body["status"] == "refused"
    assert len(chat_app.generator.calls) == 2
    assert chat_app.validator.calls == 2
    assert "Bản nháp" not in str(body)


def test_conflicting_documents_refusal_names_the_reason(chat_app: ChatApp) -> None:
    chat_app.validator.results = [rejected("wrong_version")]
    _, body = chat_app.ask("Điều kiện tốt nghiệp?")
    assert body["status"] == "refused"
    assert "mâu thuẫn" in str(body["message"])


def test_missing_evidence_rejection_uses_supplemental_retrieval_once(chat_app: ChatApp) -> None:
    chat_app.validator.results = [rejected("missing_evidence"), accepted("chk_1")]
    status, body = chat_app.ask("Điều kiện tốt nghiệp?")
    assert status == 200 and body["status"] == "answered"
    assert [c["supplemental"] for c in chat_app.retriever.calls] == [False, True]


def test_citation_without_access_is_dropped(chat_app: ChatApp) -> None:
    chat_app.retriever.behaviour = lambda q, s: found(q, chunk("chk_1"), chunk("chk_2"))
    chat_app.validator.results = [accepted("chk_1", "chk_2")]
    chat_app.sources.denied.add("/uploads/chk_2.pdf")
    _, body = chat_app.ask("Điều kiện tốt nghiệp?")
    assert body["status"] == "answered"
    assert [c["chunk_id"] for c in body["citations"]] == ["chk_1"]  # type: ignore[index]


def test_all_citations_lost_is_not_answered(chat_app: ChatApp) -> None:
    chat_app.sources.denied.add("/uploads/chk_1.pdf")
    _, body = chat_app.ask("Điều kiện tốt nghiệp?")
    assert body["status"] == "refused"
    assert "answer" not in body and "citations" not in body


def test_role_below_chunk_access_role_drops_citation(chat_app: ChatApp) -> None:
    chat_app.retriever.behaviour = lambda q, s: found(q, chunk("chk_1", access_role="lecturer"))
    _, body = chat_app.ask("Quy trình chấm điểm?")
    assert body["status"] == "refused"


def test_deadline_exceeded_is_504_and_stops_later_steps(schema_dsn: str, tmp_path: object) -> None:
    from pathlib import Path

    from tests.chat.conftest import build_chat_app

    gen = build_chat_app(schema_dsn, Path(str(tmp_path)), chat_deadline_seconds=0.2)
    app = next(gen)
    try:
        app.planner.delay = 1.0
        response = app.client.post(
            "/chat", json={"question": "Điều kiện tốt nghiệp?"}, headers=app.headers["student"]
        )
        assert response.status_code == 504
        assert response.json()["code"] == "deadline_exceeded"
        assert_same_shape(response.json(), example_body("post", "deadline_exceeded"))
        assert app.retriever.calls == [] and app.generator.calls == []
    finally:
        gen.close()


@pytest.mark.parametrize(
    "body",
    [
        {"question": "   "},
        {"question": ""},
        {"question": "x" * 1001},
        {"question": 5},
        {},
        {"clarification_id": "cl_1", "supplement": ""},
        {"question": "Hỏi gì đó", "session_id": ""},
    ],
)
def test_invalid_input_is_422(chat_app: ChatApp, body: dict[str, object]) -> None:
    response = chat_app.client.post("/chat", json=body, headers=chat_app.headers["student"])
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_input"
    assert chat_app.model_calls() == 0


def test_requires_authentication(chat_app: ChatApp) -> None:
    response = chat_app.client.post("/chat", json={"question": "Xin chào"})
    assert response.status_code == 401
    assert chat_app.model_calls() == 0
