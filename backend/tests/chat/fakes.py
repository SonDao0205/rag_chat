"""Bản giả cho các bước của điều phối hỏi đáp. Không nhập mã của W1 hay W2."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from app.chat.deadline import Deadline
from app.chat.ports import (
    ClarificationConflict,
    ClarificationNotFound,
    ClarificationRecord,
    ClarificationRequest,
    ClarificationTicket,
    EvidenceChunk,
    GeneratorDraft,
    PlannedQuery,
    PlannerOutput,
    PlanScope,
    RetrievalResult,
    ValidatedClaim,
    ValidatorResult,
)
from app.core.db import DbConnection


def chunk(
    chunk_id: str,
    *,
    access_role: str = "student",
    file_url: str | None = None,
    title: str = "Quy chế đào tạo mẫu",
) -> EvidenceChunk:
    return EvidenceChunk(
        chunk_id=chunk_id,
        version_id=f"ver_{chunk_id}",
        doc_id=f"doc_{chunk_id}",
        version="2026.1",
        title=title,
        excerpt=f"Trích đoạn {chunk_id}.",
        access_role=access_role,
        location={"page": 12, "section": "Chương III, Điều 15"},
        effective_date="2026-09-01",
        expires_on="2027-08-31",
        file_url=file_url if file_url is not None else f"/uploads/{chunk_id}.pdf",
        scores={"dense": 0.8, "bm25": 7.0, "rrf": 0.03, "rerank": 0.9},
    )


def found(query: str, *chunks: EvidenceChunk, supplemental: bool = False) -> RetrievalResult:
    return RetrievalResult(
        query=query,
        requester_role="student",
        cohort=None,
        version_ids=[c.version_id for c in chunks],
        candidates=list(chunks),
        top_score=0.9,
        supplemental_round_used=supplemental,
        insufficient_evidence=False,
    )


def missing(query: str, *, supplemental: bool = False) -> RetrievalResult:
    return RetrievalResult(
        query=query,
        requester_role="student",
        cohort=None,
        version_ids=[],
        candidates=[],
        top_score=None,
        supplemental_round_used=supplemental,
        insufficient_evidence=True,
    )


def plan_of(*texts: str, in_scope: bool = True) -> PlannerOutput:
    return PlannerOutput(
        classification="multi_intent" if len(texts) > 1 else "single_intent",
        in_scope=in_scope,
        queries=[PlannedQuery(query_id=f"q{i + 1}", text=t) for i, t in enumerate(texts)],
        scope=PlanScope(),
    )


def clarify_plan(question: str = "Bạn áp dụng cho khóa nào?") -> PlannerOutput:
    return PlannerOutput(
        classification="ambiguous",
        in_scope=True,
        queries=[],
        scope=PlanScope(),
        clarification=ClarificationRequest(required=True, field="cohort", question=question),
    )


class FakePlanner:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.behaviour: Callable[[str], PlannerOutput] = lambda q: plan_of(q)
        self.error: Exception | None = None
        self.delay = 0.0

    async def plan(
        self, question: str, *, role: str, cohort: str | None, deadline: Deadline
    ) -> PlannerOutput:
        self.calls.append({"question": question, "role": role, "cohort": cohort})
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.error is not None:
            raise self.error
        return self.behaviour(question)


class FakeRetriever:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.behaviour: Callable[[str, bool], RetrievalResult] = lambda q, s: found(
            q, chunk("chk_1")
        )

    async def retrieve(
        self,
        query: str,
        *,
        role: str,
        cohort: str | None,
        supplemental: bool,
        deadline: Deadline,
    ) -> RetrievalResult:
        self.calls.append(
            {"query": query, "role": role, "cohort": cohort, "supplemental": supplemental}
        )
        return self.behaviour(query, supplemental)


class FakeGenerator:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    async def generate(
        self,
        question: str,
        evidence: Sequence[RetrievalResult],
        *,
        deadline: Deadline,
        repair_hint: str | None = None,
    ) -> GeneratorDraft:
        self.calls.append(
            {"question": question, "evidence": list(evidence), "repair_hint": repair_hint}
        )
        return GeneratorDraft(
            draft_id=f"draft_{len(self.calls)}",
            answer_markdown=f"Bản nháp số {len(self.calls)} [1].",
            claims=[],
            context_chunk_ids=[c.chunk_id for r in evidence for c in r.candidates],
            model="fake-model",
            generated_at=datetime.now(UTC),
        )


def accepted(*chunk_ids: str) -> ValidatorResult:
    return ValidatorResult(
        draft_id="d",
        verdict="accepted",
        claims=[
            ValidatedClaim(
                claim_id=f"claim_{i}",
                supported=True,
                citation_ids=[f"cit_{cid}"],
                chunk_ids=[cid],
            )
            for i, cid in enumerate(chunk_ids)
        ],
        score=0.94,
        threshold=0.8,
    )


def rejected(reason: str = "missing_evidence") -> ValidatorResult:
    return ValidatorResult(draft_id="d", verdict="rejected", claims=[], reason=reason)


def errored() -> ValidatorResult:
    return ValidatorResult(draft_id="d", verdict="error", claims=[], reason="validator_unavailable")


class FakeValidator:
    def __init__(self) -> None:
        self.calls = 0
        self.results: list[ValidatorResult] = [accepted("chk_1")]

    async def validate(
        self, draft: GeneratorDraft, evidence: Sequence[RetrievalResult], *, deadline: Deadline
    ) -> ValidatorResult:
        index = min(self.calls, len(self.results) - 1)
        self.calls += 1
        return self.results[index]


@dataclass
class _Ticket:
    user_id: str
    session_id: str
    question: str
    expires_at: datetime
    state: str = "open"


@dataclass
class FakeClarificationStore:
    tickets: dict[str, _Ticket] = field(default_factory=dict)
    completed: list[str] = field(default_factory=list)
    released: list[str] = field(default_factory=list)

    async def create(
        self, *, user_id: str, session_id: str, question: str, field: str | None, message: str
    ) -> ClarificationTicket:
        clarification_id = f"cl_{len(self.tickets) + 1}"
        expires = datetime.now(UTC) + timedelta(minutes=30)
        self.tickets[clarification_id] = _Ticket(user_id, session_id, question, expires)
        return ClarificationTicket(clarification_id=clarification_id, expires_at=expires)

    async def claim(self, *, user_id: str, clarification_id: str) -> ClarificationRecord:
        ticket = self.tickets.get(clarification_id)
        if ticket is None or ticket.user_id != user_id or ticket.state == "done":
            raise ClarificationNotFound
        if ticket.state == "claimed":
            raise ClarificationConflict
        ticket.state = "claimed"
        return ClarificationRecord(clarification_id, ticket.session_id, ticket.question)

    async def complete(self, clarification_id: str) -> None:
        self.tickets[clarification_id].state = "done"
        self.completed.append(clarification_id)

    async def release(self, clarification_id: str) -> None:
        self.tickets[clarification_id].state = "open"
        self.released.append(clarification_id)


_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_PHONE = re.compile(r"\b0\d{9}\b")


class FakePii:
    def scrub(self, text: str) -> str:
        return _PHONE.sub("[SĐT]", _EMAIL.sub("[EMAIL]", text))


class FakeSourceAccess:
    """Cho mở mọi tệp trừ các file_url nằm trong denied."""

    def __init__(self) -> None:
        self.denied: set[str] = set()

    def can_open(self, connection: DbConnection, file_url: str, role: str) -> bool:
        return file_url not in self.denied
