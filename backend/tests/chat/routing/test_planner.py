"""Test planner với ModelClient giả, không gọi mạng."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence
from typing import Any

import pytest

from app.chat.routing import Classification, PlannerOutput, PrincipalScope, plan
from app.models import (
    ChatMessage,
    ModelDeadlineExceeded,
    ModelError,
    ModelReply,
    ModelRole,
    ModelUnavailable,
    ResponseFormat,
)

STUDENT = PrincipalScope("student", "student", "K2022")
NO_COHORT = PrincipalScope("student", "student", None)
LECTURER = PrincipalScope("lecturer", "lecturer", "K2022")
MULTI = "Điều kiện tốt nghiệp và chuẩn ngoại ngữ đầu ra khóa 2022"

GOOD_PLAN = {
    "queries": [
        {
            "text": "Điều kiện tốt nghiệp khóa 2022",
            "intent": "dieu_kien_tot_nghiep",
            "cohort": "K2022",
        },
        {
            "text": "Chuẩn ngoại ngữ đầu ra khóa 2022",
            "intent": "chuan_ngoai_ngu",
            "cohort": "K2022",
        },
    ]
}
DUPLICATE_PLAN = {
    "queries": [
        {"text": "Điều kiện tốt nghiệp", "intent": "a", "cohort": "K2022"},
        {"text": "Điều kiện tốt nghiệp", "intent": "a", "cohort": "K2022"},
        {"text": "Thời tiết hôm nay", "intent": "b", "cohort": "K2022"},
    ]
}


class FakeModel:
    def __init__(self, *replies: str | ModelError) -> None:
        self.replies = list(replies)
        self.calls: list[list[ChatMessage]] = []

    async def complete(
        self,
        role: ModelRole,
        messages: Sequence[ChatMessage],
        *,
        response_format: ResponseFormat | None = None,
        deadline: float | None = None,
        request_id: str | None = None,
    ) -> ModelReply:
        assert role is ModelRole.PLANNER
        assert response_format == "json"
        self.calls.append(list(messages))
        reply = self.replies.pop(0)
        if isinstance(reply, ModelError):
            raise reply
        return ModelReply(reply, "planner-a", role)


def run_plan(question: str, scope: PrincipalScope, model: FakeModel) -> PlannerOutput:
    return asyncio.run(plan(question, principal_scope=scope, model=model))


def test_multi_intent_plan_matches_contract_example() -> None:
    model = FakeModel(json.dumps(GOOD_PLAN))
    out = run_plan(MULTI, STUDENT, model)
    assert out.to_dict() == {
        "classification": "multi_intent",
        "in_scope": True,
        "queries": [
            {
                "query_id": "q1",
                "text": "Điều kiện tốt nghiệp khóa 2022",
                "intent": "dieu_kien_tot_nghiep",
                "cohort": "K2022",
            },
            {
                "query_id": "q2",
                "text": "Chuẩn ngoại ngữ đầu ra khóa 2022",
                "intent": "chuan_ngoai_ngu",
                "cohort": "K2022",
            },
        ],
        "scope": {
            "cohort": "K2022",
            "cohort_source": "question",
            "requester_role": "student",
            "access_role": "student",
        },
        "clarification": None,
        "plan_valid": True,
        "repair_attempted": False,
        "fallback_to_original": False,
    }
    assert len(model.calls) == 1


def test_ambiguous_matches_contract_example_and_skips_model() -> None:
    model = FakeModel()
    out = run_plan("Điều kiện tốt nghiệp là gì?", NO_COHORT, model)
    assert out.to_dict() == {
        "classification": "ambiguous",
        "in_scope": True,
        "queries": [],
        "scope": {
            "cohort": None,
            "cohort_source": "none",
            "requester_role": "student",
            "access_role": "student",
        },
        "clarification": {
            "required": True,
            "field": "cohort",
            "question": "Bạn cho biết đang áp dụng quy chế cho khóa nào?",
        },
        "plan_valid": True,
        "repair_attempted": False,
        "fallback_to_original": False,
    }
    assert model.calls == []


def test_invalid_plan_after_repair_matches_contract_example() -> None:
    model = FakeModel(json.dumps(DUPLICATE_PLAN), json.dumps(DUPLICATE_PLAN))
    out = run_plan("Điều kiện tốt nghiệp và chuẩn ngoại ngữ", LECTURER, model)
    assert out.to_dict() == {
        "classification": "multi_intent",
        "in_scope": True,
        "queries": [],
        "scope": {
            "cohort": "K2022",
            "cohort_source": "profile",
            "requester_role": "lecturer",
            "access_role": "lecturer",
        },
        "clarification": None,
        "plan_valid": False,
        "repair_attempted": True,
        "fallback_to_original": True,
        "error": {
            "code": "plan_invalid",
            "message": "Kế hoạch có truy vấn con trùng lặp hoặc ngoài phạm vi.",
        },
    }
    assert len(model.calls) == 2


def test_repair_succeeds_on_second_try() -> None:
    model = FakeModel(json.dumps(DUPLICATE_PLAN), json.dumps(GOOD_PLAN))
    out = run_plan(MULTI, STUDENT, model)
    assert out.plan_valid and out.repair_attempted and not out.fallback_to_original
    assert len(out.queries) == 2
    assert "bị loại vì" in model.calls[1][1].content


def test_non_json_reply_triggers_repair_then_fallback() -> None:
    model = FakeModel("không phải json", "{hỏng")
    out = run_plan(MULTI, STUDENT, model)
    assert out.fallback_to_original and out.repair_attempted and not out.plan_valid
    assert out.error is not None and out.error.code == "plan_invalid"


@pytest.mark.parametrize("error", [ModelUnavailable(), ModelDeadlineExceeded()])
def test_planner_unavailable_falls_back_to_original_question(error: ModelError) -> None:
    out = run_plan(MULTI, STUDENT, FakeModel(error))
    assert out.fallback_to_original and not out.plan_valid
    assert out.queries == []
    assert out.error is not None and out.error.code == "plan_invalid"
    assert out.classification is Classification.MULTI_INTENT


def test_planner_error_during_repair_keeps_repair_flag() -> None:
    out = run_plan(MULTI, STUDENT, FakeModel(json.dumps(DUPLICATE_PLAN), ModelUnavailable()))
    assert out.fallback_to_original and out.repair_attempted


def test_direct_question_has_single_original_query_and_no_model_call() -> None:
    model = FakeModel()
    out = run_plan("Quyết định 123/QĐ-HV nói gì về học phí?", NO_COHORT, model)
    assert out.classification is Classification.DIRECT
    assert [q.text for q in out.queries] == ["Quyết định 123/QĐ-HV nói gì về học phí?"]
    assert out.scope.cohort_source == "none"
    assert model.calls == []


def test_out_of_scope() -> None:
    model = FakeModel()
    out = run_plan("Lịch thi của tôi tuần sau là khi nào?", STUDENT, model)
    assert out.classification is Classification.OUT_OF_SCOPE
    assert out.in_scope is False and out.queries == []
    assert model.calls == []


@pytest.mark.parametrize(
    ("question", "profile", "cohort", "source"),
    [
        ("Học phí khóa 2023 là bao nhiêu?", "K2022", "K2023", "question"),
        ("Học phí là bao nhiêu?", "K2022", "K2022", "profile"),
        ("Thư viện mở cửa mấy giờ?", None, None, "none"),
    ],
)
def test_cohort_source_priority(
    question: str, profile: str | None, cohort: str | None, source: str
) -> None:
    out = run_plan(question, PrincipalScope("student", "student", profile), FakeModel())
    assert (out.scope.cohort, out.scope.cohort_source) == (cohort, source)


def test_planner_prompt_masks_nothing_itself_but_carries_question() -> None:
    model = FakeModel(json.dumps(GOOD_PLAN))
    run_plan(MULTI, STUDENT, model)
    assert MULTI in model.calls[0][1].content


def test_fake_model_contract_untyped_shape() -> None:
    reply: Any = json.loads(json.dumps(GOOD_PLAN))
    assert len(reply["queries"]) == 2
