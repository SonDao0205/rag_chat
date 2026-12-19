"""Định tuyến câu hỏi: phân loại bằng quy tắc, câu nhiều ý đi qua Planner.

Hàm công khai `plan(...)` luôn trả `PlannerOutput`, không ném lỗi mô hình: Planner lỗi
hoặc kế hoạch vẫn sai sau một lượt sửa thì rơi về câu hỏi gốc (`fallback_to_original`).
"""

from __future__ import annotations

import json
import logging
from typing import Any

from app.chat.routing.classifier import classify, resolve_cohort_source
from app.chat.routing.types import (
    CLARIFICATION_FIELD,
    CLARIFICATION_QUESTION,
    PLAN_INVALID_CODE,
    Clarification,
    Classification,
    PlanError,
    PlannerOutput,
    PrincipalScope,
    Scope,
    SubQuery,
)
from app.chat.routing.validator import MAX_QUERIES, validate_plan
from app.models import ChatMessage, ModelClient, ModelError, ModelRole

logger = logging.getLogger(__name__)

PLAN_INVALID_MESSAGE = "Kế hoạch có truy vấn con trùng lặp hoặc ngoài phạm vi."

_SYSTEM_PROMPT = (
    "Bạn là bộ lập kế hoạch truy xuất cho trợ lý tra cứu quy chế đào tạo. "
    f"Tách câu hỏi thành 1 đến {MAX_QUERIES} truy vấn con độc lập, mỗi truy vấn là một câu "
    "tìm kiếm ngắn bằng tiếng Việt, không trùng nhau, không thêm chủ đề ngoài câu hỏi. "
    'Chỉ trả JSON dạng {"queries":[{"text":"...","intent":"snake_case","cohort":"K2022"|null}]}. '
    "Không giải thích."
)


def _build_messages(question: str, scope: Scope, problems: list[str] | None) -> list[ChatMessage]:
    cohort = scope.cohort or "không rõ"
    user = f"Khóa áp dụng: {cohort}\nCâu hỏi: {question}"
    if problems:
        user += "\nKế hoạch trước bị loại vì: " + "; ".join(problems) + "\nHãy lập lại."
    return [ChatMessage("system", _SYSTEM_PROMPT), ChatMessage("user", user)]


async def _ask_planner(
    model: ModelClient,
    question: str,
    scope: Scope,
    problems: list[str] | None,
    deadline: float | None,
    request_id: str | None,
) -> Any:
    reply = await model.complete(
        ModelRole.PLANNER,
        _build_messages(question, scope, problems),
        response_format="json",
        deadline=deadline,
        request_id=request_id,
    )
    return json.loads(reply.content)


async def plan(
    question: str,
    *,
    principal_scope: PrincipalScope,
    model: ModelClient,
    deadline: float | None = None,
    request_id: str | None = None,
) -> PlannerOutput:
    """Định tuyến một câu hỏi và trả kế hoạch khớp hợp đồng planner_output."""
    cohort, source = resolve_cohort_source(question, principal_scope.cohort)
    scope = Scope(
        cohort=cohort,
        cohort_source=source,
        requester_role=principal_scope.requester_role,
        access_role=principal_scope.access_role,
    )
    classification = classify(question, profile_cohort=principal_scope.cohort)

    if classification is Classification.OUT_OF_SCOPE:
        return PlannerOutput(classification, in_scope=False, scope=scope)
    if classification is Classification.AMBIGUOUS:
        clarification = Clarification(True, CLARIFICATION_FIELD, CLARIFICATION_QUESTION)
        return PlannerOutput(
            classification, in_scope=True, scope=scope, clarification=clarification
        )
    if classification is Classification.DIRECT:
        query = SubQuery("q1", question.strip(), "direct", scope.cohort)
        return PlannerOutput(classification, in_scope=True, scope=scope, queries=[query])

    problems: list[str] | None = None
    repair_attempted = False
    for attempt in range(2):
        try:
            raw = await _ask_planner(model, question, scope, problems, deadline, request_id)
        except ModelError as exc:
            logger.warning("planner_failed type=%s", type(exc).__name__)
            return _fallback(classification, scope, repair_attempted, planner_error=True)
        except ValueError:
            raw = None
        result = validate_plan(raw, question=question, scope=scope)
        if result.valid:
            return PlannerOutput(
                classification,
                in_scope=True,
                scope=scope,
                queries=result.queries,
                repair_attempted=repair_attempted,
            )
        problems = result.problems if raw is not None else ["Phản hồi không phải JSON hợp lệ."]
        if attempt == 0:
            repair_attempted = True
    return _fallback(classification, scope, repair_attempted, planner_error=False)


def _fallback(
    classification: Classification,
    scope: Scope,
    repair_attempted: bool,
    *,
    planner_error: bool,
) -> PlannerOutput:
    """Dùng câu hỏi gốc: không có truy vấn con, `plan_valid=false`."""
    message = (
        "Không lập được kế hoạch do Planner không phản hồi."
        if planner_error
        else PLAN_INVALID_MESSAGE
    )
    return PlannerOutput(
        classification,
        in_scope=True,
        scope=scope,
        plan_valid=False,
        repair_attempted=repair_attempted,
        fallback_to_original=True,
        error=PlanError(PLAN_INVALID_CODE, message),
    )
