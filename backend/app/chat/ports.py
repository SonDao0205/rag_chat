"""Cổng giữa điều phối hỏi đáp (P3-G) và các bước do worker khác viết.

Kiểu dữ liệu bám contracts/chat/internal/*. Mỗi bước là một Protocol bất
đồng bộ để điều phối chỉ phụ thuộc giao diện, test thay bằng bản giả và
người ghép nối bản thật sau. Không nhập mã của routing, retrieval, generation
hay verification ở đây.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol

from app.chat.deadline import Deadline
from app.core.db import DbConnection

# ---- planner_output -----------------------------------------------------


@dataclass(frozen=True)
class PlannedQuery:
    query_id: str
    text: str
    intent: str | None = None
    cohort: str | None = None


@dataclass(frozen=True)
class PlanScope:
    cohort: str | None = None
    cohort_source: str = "none"
    requester_role: str = "student"
    access_role: str = "student"


@dataclass(frozen=True)
class ClarificationRequest:
    required: bool
    field: str | None = None
    question: str | None = None


@dataclass(frozen=True)
class PlannerOutput:
    classification: str
    in_scope: bool
    queries: Sequence[PlannedQuery]
    scope: PlanScope
    clarification: ClarificationRequest | None = None
    plan_valid: bool = True
    repair_attempted: bool = False
    fallback_to_original: bool = False
    error: Mapping[str, str] | None = None


# ---- retrieval_result ---------------------------------------------------


@dataclass(frozen=True)
class EvidenceChunk:
    chunk_id: str
    version_id: str
    doc_id: str
    version: str
    title: str
    excerpt: str
    access_role: str = "student"
    location: Mapping[str, Any] = field(default_factory=dict)
    effective_date: str | None = None
    expires_on: str | None = None
    file_url: str | None = None
    scores: Mapping[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class RetrievalResult:
    query: str
    requester_role: str
    cohort: str | None
    version_ids: Sequence[str]
    candidates: Sequence[EvidenceChunk]
    top_score: float | None
    supplemental_round_used: bool
    insufficient_evidence: bool


# ---- generator_draft ----------------------------------------------------


@dataclass(frozen=True)
class DraftClaim:
    claim_id: str
    text: str
    citation_ids: Sequence[str]


@dataclass(frozen=True)
class GeneratorDraft:
    draft_id: str
    answer_markdown: str
    claims: Sequence[DraftClaim]
    context_chunk_ids: Sequence[str]
    model: str
    generated_at: datetime | None = None


# ---- validator_result ---------------------------------------------------

Verdict = Literal["accepted", "rejected", "error"]


@dataclass(frozen=True)
class ValidatedClaim:
    claim_id: str
    supported: bool
    citation_ids: Sequence[str]
    chunk_ids: Sequence[str]
    reason: str | None = None


@dataclass(frozen=True)
class ValidatorResult:
    draft_id: str
    verdict: Verdict
    claims: Sequence[ValidatedClaim]
    score: float | None = None
    threshold: float | None = None
    reason: str | None = None
    # Câu trả lời đã đánh số lại [n] khớp thứ tự trích dẫn; None thì dùng bản nháp nguyên văn.
    answer_markdown: str | None = None


# ---- làm rõ -------------------------------------------------------------


class ClarificationNotFound(Exception):
    """Mã làm rõ không tồn tại, đã dùng, hết hạn hoặc thuộc tài khoản khác."""


class ClarificationConflict(Exception):
    """Mã làm rõ đang được một yêu cầu khác xử lý."""


@dataclass(frozen=True)
class ClarificationTicket:
    clarification_id: str
    expires_at: datetime


@dataclass(frozen=True)
class ClarificationRecord:
    clarification_id: str
    session_id: str | None
    question: str


# ---- Protocol ------------------------------------------------------------


class Planner(Protocol):
    async def plan(
        self, question: str, *, role: str, cohort: str | None, deadline: Deadline
    ) -> PlannerOutput: ...


class Retriever(Protocol):
    async def retrieve(
        self,
        query: str,
        *,
        role: str,
        cohort: str | None,
        supplemental: bool,
        deadline: Deadline,
    ) -> RetrievalResult: ...


class Generator(Protocol):
    async def generate(
        self,
        question: str,
        evidence: Sequence[RetrievalResult],
        *,
        deadline: Deadline,
        repair_hint: str | None = None,
    ) -> GeneratorDraft: ...


class Validator(Protocol):
    async def validate(
        self,
        draft: GeneratorDraft,
        evidence: Sequence[RetrievalResult],
        *,
        deadline: Deadline,
    ) -> ValidatorResult: ...


class ClarificationStore(Protocol):
    async def create(
        self,
        *,
        user_id: str,
        session_id: str,
        question: str,
        field: str | None,
        message: str,
    ) -> ClarificationTicket: ...

    async def claim(self, *, user_id: str, clarification_id: str) -> ClarificationRecord:
        """Khóa mã để xử lý. Ném ClarificationNotFound hoặc ClarificationConflict."""
        ...

    async def complete(self, clarification_id: str) -> None: ...

    async def release(self, clarification_id: str) -> None: ...


class PiiFilter(Protocol):
    def scrub(self, text: str) -> str: ...


class SourceAccess(Protocol):
    def can_open(self, connection: DbConnection, file_url: str, role: str) -> bool:
        """Role có được mở tệp nguồn ở file_url không (đồng bộ, chạy trong thread DB)."""
        ...
