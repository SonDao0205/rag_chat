"""Adapter nối các bước của P3 vào Protocol của điều phối (app/chat/ports.py).

Planner và lớp gọi mô hình (P3-A/B) dùng mốc deadline `time.monotonic()`, truy xuất,
Generator và Validator (P3-C/D/E) dùng kiểu `app.retrieval` riêng, mã làm rõ (P3-F) là
đồng bộ. Mỗi lớp dưới đây đổi một bên sang kiểu bên kia mà không đổi hành vi của chúng.
"""

from __future__ import annotations

import re
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Final

from app.chat import ports
from app.chat.clarification import (
    ClarificationConflict as ServiceConflict,
)
from app.chat.clarification import (
    ClarificationNotFound as ServiceNotFound,
)
from app.chat.clarification import ClarificationService
from app.chat.db import DbRunner
from app.chat.deadline import Deadline
from app.chat.generation import DraftFormatError, Generator, ModelCallError
from app.chat.generation import GeneratorDraft as RawDraft
from app.chat.routing import PrincipalScope, plan
from app.chat.verification import ValidationResult, Validator
from app.models import (
    ChatMessage,
    ModelClient,
    ModelError,
    ModelReply,
    ModelRole,
    ResponseFormat,
)
from app.retrieval import Candidate, Retriever
from app.retrieval import RetrievalResult as RawRetrieval

_INLINE: Final = re.compile(r"\[(\d+(?:\s*[,;]\s*\d+)*)\]")

# Gợi ý sửa gửi cho Generator ở lần sinh lại; viết cố định, không lặp nội dung bản nháp.
_REPAIR_TEXT: Final = {
    "missing_evidence": "Chỉ nêu phần có căn cứ trong NGUỒN, bỏ ý nguồn không nói tới.",
    "wrong_version": "Chỉ trích dẫn nguồn của phiên bản hiện hành được cấp.",
    "conflicting_sources": "Các nguồn có thể mâu thuẫn; nêu rõ nguồn nào nói gì.",
    "unsupported_claim": "Mỗi khẳng định phải có số nguồn đúng và con số đúng như trong NGUỒN.",
}
_FORMAT_RETRY: Final = "Chỉ trả về đúng một đối tượng JSON theo định dạng yêu cầu."


# ---- mô hình --------------------------------------------------------------


class ModelBridge:
    """ModelClient của P3-A thành ModelPort của Generator và Validator."""

    def __init__(self, client: ModelClient) -> None:
        self._client = client

    async def complete(
        self,
        role: str,
        messages: Sequence[Mapping[str, str]],
        *,
        response_format: Mapping[str, str] | None = None,
        deadline: float | None = None,
    ) -> ModelReply:
        fmt: ResponseFormat | None = None
        if response_format is not None:
            fmt = "json" if response_format.get("type") == "json_object" else "text"
        chat = [ChatMessage(m["role"], m["content"]) for m in messages]  # type: ignore[arg-type]
        try:
            return await self._client.complete(
                ModelRole(role), chat, response_format=fmt, deadline=deadline
            )
        except ModelError as error:
            raise ModelCallError(type(error).__name__) from error


# ---- Planner --------------------------------------------------------------


def _monotonic(deadline: Deadline) -> float:
    return time.monotonic() + deadline.remaining()


class PlannerAdapter:
    def __init__(self, client: ModelClient) -> None:
        self._client = client

    async def plan(
        self, question: str, *, role: str, cohort: str | None, deadline: Deadline
    ) -> ports.PlannerOutput:
        output = await plan(
            question,
            principal_scope=PrincipalScope(requester_role=role, access_role=role, cohort=cohort),
            model=self._client,
            deadline=_monotonic(deadline),
        )
        clarification = output.clarification
        return ports.PlannerOutput(
            classification=output.classification.value,
            in_scope=output.in_scope,
            queries=[
                ports.PlannedQuery(q.query_id, q.text, q.intent, q.cohort) for q in output.queries
            ],
            scope=ports.PlanScope(
                cohort=output.scope.cohort,
                cohort_source=output.scope.cohort_source,
                requester_role=output.scope.requester_role,
                access_role=output.scope.access_role,
            ),
            clarification=None
            if clarification is None
            else ports.ClarificationRequest(
                clarification.required, clarification.field, clarification.question
            ),
            plan_valid=output.plan_valid,
            repair_attempted=output.repair_attempted,
            fallback_to_original=output.fallback_to_original,
            error=None if output.error is None else output.error.to_dict(),
        )


# ---- truy xuất ------------------------------------------------------------


@dataclass(frozen=True)
class RetrievedEvidence(ports.EvidenceChunk):
    """EvidenceChunk kèm Candidate gốc (có `text` đầy đủ) cho Generator và Validator."""

    source: Candidate | None = None


@dataclass(frozen=True)
class Retrieved(ports.RetrievalResult):
    """RetrievalResult của điều phối kèm kết quả gốc của P3-C."""

    raw: RawRetrieval | None = None


def _iso(value: date | None) -> str | None:
    return None if value is None else value.isoformat()


def _evidence(item: Candidate) -> RetrievedEvidence:
    return RetrievedEvidence(
        chunk_id=item.chunk_id,
        version_id=item.version_id,
        doc_id=item.doc_id,
        version=item.version,
        title=item.title,
        excerpt=item.excerpt,
        access_role=item.access_role,
        location=item.location,
        effective_date=_iso(item.effective_date),
        expires_on=_iso(item.expires_on),
        file_url=item.file_url,
        scores=item.scores.as_payload(),
        source=item,
    )


class RetrieverAdapter:
    """Chạy Retriever đồng bộ trong thread DB với một kết nối của pool."""

    def __init__(self, retriever: Retriever, db: DbRunner) -> None:
        self._retriever = retriever
        self._db = db

    async def retrieve(
        self,
        query: str,
        *,
        role: str,
        cohort: str | None,
        supplemental: bool,
        deadline: Deadline,
    ) -> ports.RetrievalResult:
        raw = await self._db.run(
            lambda connection: self._retriever.retrieve(
                connection, query, role=role, cohort=cohort, supplemental=supplemental
            )
        )
        return Retrieved(
            query=raw.query,
            requester_role=raw.requester_role,
            cohort=raw.cohort,
            version_ids=raw.version_ids,
            candidates=tuple(_evidence(item) for item in raw.candidates),
            top_score=raw.top_score,
            supplemental_round_used=raw.supplemental_round_used,
            insufficient_evidence=raw.insufficient_evidence,
            raw=raw,
        )


class UnavailableRetriever:
    """Thay Retriever khi chỉ mục không có sẵn: mọi câu hỏi nhận 503 thay vì lỗi lúc khởi động."""

    async def retrieve(
        self,
        query: str,
        *,
        role: str,
        cohort: str | None,
        supplemental: bool,
        deadline: Deadline,
    ) -> ports.RetrievalResult:
        raise RuntimeError("Chỉ mục truy xuất chưa sẵn sàng")


def _raw_results(results: Sequence[ports.RetrievalResult]) -> list[RawRetrieval]:
    raws: list[RawRetrieval] = []
    for result in results:
        if not isinstance(result, Retrieved) or result.raw is None:
            raise TypeError("Kết quả truy xuất không đến từ RetrieverAdapter")
        raws.append(result.raw)
    return raws


def merge_retrievals(results: Sequence[ports.RetrievalResult]) -> RawRetrieval:
    """Gộp kết quả của các truy vấn con thành một: ứng viên xen kẽ theo hạng, bỏ trùng chunk.

    Xen kẽ để giới hạn số nguồn của Generator vẫn có đại diện của từng truy vấn con.
    """
    raws = _raw_results(results)
    if len(raws) == 1:
        return raws[0]
    seen: set[str] = set()
    candidates: list[Candidate] = []
    depth = max((len(r.candidates) for r in raws), default=0)
    for rank in range(depth):
        for raw in raws:
            if rank < len(raw.candidates):
                item = raw.candidates[rank]
                if item.chunk_id not in seen:
                    seen.add(item.chunk_id)
                    candidates.append(item)
    tops = [r.top_score for r in raws if r.top_score is not None]
    first = raws[0]
    return RawRetrieval(
        query=" | ".join(r.query for r in raws),
        requester_role=first.requester_role,
        cohort=first.cohort,
        version_ids=tuple(dict.fromkeys(v for r in raws for v in r.version_ids)),
        candidates=tuple(candidates),
        top_score=min(tops) if tops else None,
        supplemental_round_used=any(r.supplemental_round_used for r in raws),
        insufficient_evidence=any(r.insufficient_evidence for r in raws),
    )


# ---- Generator và Validator -----------------------------------------------


def _to_draft(raw: RawDraft) -> ports.GeneratorDraft:
    return AdaptedDraft(
        draft_id=raw.draft_id,
        answer_markdown=raw.answer_markdown,
        claims=tuple(ports.DraftClaim(c.claim_id, c.text, c.citation_ids) for c in raw.claims),
        context_chunk_ids=raw.context_chunk_ids,
        model=raw.model,
        generated_at=None,
        raw=raw,
    )


@dataclass(frozen=True)
class AdaptedDraft(ports.GeneratorDraft):
    """Bản nháp của điều phối kèm bản nháp gốc (có `citation_chunks`) cho Validator."""

    raw: RawDraft | None = None


class GeneratorAdapter:
    def __init__(self, generator: Generator) -> None:
        self._generator = generator

    async def generate(
        self,
        question: str,
        evidence: Sequence[ports.RetrievalResult],
        *,
        deadline: Deadline,
        repair_hint: str | None = None,
    ) -> ports.GeneratorDraft:
        merged = merge_retrievals(evidence)
        asked = question
        if repair_hint is not None:
            asked += "\n\nLưu ý khi viết lại: " + _REPAIR_TEXT.get(
                repair_hint, "Chỉ trả lời phần có căn cứ trong NGUỒN."
            )
        try:
            draft = await self._generator.generate(
                asked, merged.candidates, deadline=_monotonic(deadline)
            )
        except DraftFormatError:
            # Một lần thử lại cho phản hồi sai dạng; vẫn sai thì lỗi dịch vụ.
            draft = await self._generator.generate(
                asked + "\n\n" + _FORMAT_RETRY, merged.candidates, deadline=_monotonic(deadline)
            )
        return _to_draft(draft)


class ValidatorAdapter:
    def __init__(self, validator: Validator) -> None:
        self._validator = validator

    async def validate(
        self,
        draft: ports.GeneratorDraft,
        evidence: Sequence[ports.RetrievalResult],
        *,
        deadline: Deadline,
    ) -> ports.ValidatorResult:
        if not isinstance(draft, AdaptedDraft) or draft.raw is None:
            raise TypeError("Bản nháp không đến từ GeneratorAdapter")
        result = await self._validator.validate(
            draft.raw, merge_retrievals(evidence), deadline=_monotonic(deadline), today=None
        )
        if result.accepted:
            return _accepted(draft, result)
        return ports.ValidatorResult(
            draft_id=result.draft_id,
            verdict=result.verdict,  # type: ignore[arg-type]
            claims=[
                ports.ValidatedClaim(c.claim_id, c.supported, c.citation_ids, c.chunk_ids, c.reason)
                for c in result.claims
            ],
            score=result.score,
            threshold=result.threshold,
            reason=result.reason,
        )


# ---- làm rõ ---------------------------------------------------------------


def _accepted(draft: AdaptedDraft, result: ValidationResult) -> ports.ValidatorResult:
    """Kết quả đạt với trích dẫn đánh số liên tục 1..k theo mã nguồn tăng dần.

    Giao diện hiểu `[n]` là trích dẫn thứ n trong danh sách trả về, còn Generator đánh số
    theo vị trí nguồn được cấp (có thể cách quãng). Mỗi trích dẫn thành một mục `claims`
    để điều phối giữ đúng thứ tự, và câu trả lời được viết lại `[n]` theo thứ tự đó.
    """
    order = {c.citation_id: index for index, c in enumerate(result.citations, start=1)}
    by_number = {
        int(c.citation_id.removeprefix("cit_")): order[c.citation_id] for c in result.citations
    }

    def rewrite(match: re.Match[str]) -> str:
        parts = [int(p) for p in re.split(r"[,;]", match.group(1))]
        kept = sorted({by_number[p] for p in parts if p in by_number})
        return "" if not kept else "[" + ", ".join(str(n) for n in kept) + "]"

    answer = _INLINE.sub(rewrite, draft.answer_markdown)
    return ports.ValidatorResult(
        draft_id=result.draft_id,
        verdict="accepted",
        claims=[
            ports.ValidatedClaim(f"src_{n}", True, [c.citation_id], [c.chunk_id])
            for n, c in enumerate(result.citations, start=1)
        ],
        score=result.score,
        threshold=result.threshold,
        answer_markdown=answer,
    )


class ClarificationAdapter:
    """ClarificationService đồng bộ thành ClarificationStore bất đồng bộ.

    Token khóa giữ trong bộ nhớ theo mã; tiến trình chết thì khóa hết theo TTL của mã.
    """

    def __init__(self, service: ClarificationService, db: DbRunner) -> None:
        self._service = service
        self._db = db
        self._held: dict[str, tuple[str, str]] = {}

    async def create(
        self,
        *,
        user_id: str,
        session_id: str,
        question: str,
        field: str | None,
        message: str,
    ) -> ports.ClarificationTicket:
        record = await self._db.run(
            lambda c: self._service.create(
                c,
                user_id=user_id,
                question=question,
                session_id=session_id,
                field=field or "cohort",
            )
        )
        return ports.ClarificationTicket(record.clarification_id, record.expires_at)

    async def claim(self, *, user_id: str, clarification_id: str) -> ports.ClarificationRecord:
        try:
            record, token = await self._db.run(
                lambda c: self._service.claim(c, clarification_id, user_id)
            )
        except ServiceNotFound as error:
            raise ports.ClarificationNotFound() from error
        except ServiceConflict as error:
            raise ports.ClarificationConflict() from error
        self._held[clarification_id] = (user_id, token)
        return ports.ClarificationRecord(
            record.clarification_id, record.session_id, record.question
        )

    async def complete(self, clarification_id: str) -> None:
        user_id, token = self._held.pop(clarification_id)
        await self._db.run(lambda c: self._service.complete(c, clarification_id, user_id, token))

    async def release(self, clarification_id: str) -> None:
        user_id, token = self._held.pop(clarification_id)
        await self._db.run(lambda c: self._service.release(c, clarification_id, user_id, token))
