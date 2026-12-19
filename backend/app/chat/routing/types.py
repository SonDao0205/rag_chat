"""Kiểu dữ liệu của định tuyến: phân loại, phạm vi và kế hoạch Planner.

`PlannerOutput.to_dict()` khớp hợp đồng contracts/chat/internal/planner_output.json.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Literal


class Classification(StrEnum):
    DIRECT = "direct"
    MULTI_INTENT = "multi_intent"
    AMBIGUOUS = "ambiguous"
    OUT_OF_SCOPE = "out_of_scope"


type CohortSource = Literal["question", "profile", "none"]

CLARIFICATION_FIELD = "cohort"
CLARIFICATION_QUESTION = "Bạn cho biết đang áp dụng quy chế cho khóa nào?"
PLAN_INVALID_CODE = "plan_invalid"


@dataclass(frozen=True, slots=True)
class PrincipalScope:
    """Thông tin người hỏi mà định tuyến cần: role và khóa trong hồ sơ."""

    requester_role: str
    access_role: str
    cohort: str | None = None


@dataclass(frozen=True, slots=True)
class Scope:
    cohort: str | None
    cohort_source: CohortSource
    requester_role: str
    access_role: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "cohort": self.cohort,
            "cohort_source": self.cohort_source,
            "requester_role": self.requester_role,
            "access_role": self.access_role,
        }


@dataclass(frozen=True, slots=True)
class SubQuery:
    query_id: str
    text: str
    intent: str
    cohort: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "query_id": self.query_id,
            "text": self.text,
            "intent": self.intent,
            "cohort": self.cohort,
        }


@dataclass(frozen=True, slots=True)
class Clarification:
    required: bool
    field: str
    question: str

    def to_dict(self) -> dict[str, Any]:
        return {"required": self.required, "field": self.field, "question": self.question}


@dataclass(frozen=True, slots=True)
class PlanError:
    code: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": self.message}


@dataclass(frozen=True, slots=True)
class PlannerOutput:
    classification: Classification
    in_scope: bool
    scope: Scope
    queries: list[SubQuery] = field(default_factory=list)
    clarification: Clarification | None = None
    plan_valid: bool = True
    repair_attempted: bool = False
    fallback_to_original: bool = False
    error: PlanError | None = None

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "classification": self.classification.value,
            "in_scope": self.in_scope,
            "queries": [query.to_dict() for query in self.queries],
            "scope": self.scope.to_dict(),
            "clarification": self.clarification.to_dict() if self.clarification else None,
            "plan_valid": self.plan_valid,
            "repair_attempted": self.repair_attempted,
            "fallback_to_original": self.fallback_to_original,
        }
        if self.error is not None:
            data["error"] = self.error.to_dict()
        return data
