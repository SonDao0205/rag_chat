"""Điều phối một lượt hỏi đáp (P3-G.1, G.2, G.5).

Trình tự: giới hạn tần suất, kiểm phiên và mã làm rõ, quota ngày, lọc PII,
Planner, truy xuất từng truy vấn con, kiểm tra bao phủ, Generator, Validator,
kiểm lại quyền nguồn rồi mới trả phản hồi cuối. Ngân sách mỗi yêu cầu: một lượt
truy xuất bổ sung và một lần sinh lại (kèm gợi ý sửa). Planner tự lo việc sửa kế
hoạch của nó. Chỉ bản nháp được Validator chấp nhận mới thành answered.

Deadline tổng đi xuống mọi bước. Lỗi dịch vụ mô hình thành 503 và không lộ bản
nháp hay chi tiết nội bộ. Log chỉ ghi tên kiểu lỗi, không ghi câu hỏi.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Final

from app.accounts import role_meets
from app.auth.principal import AuthPrincipal
from app.chat.db import DbRunner
from app.chat.deadline import Deadline
from app.chat.feedback.service import FeedbackService
from app.chat.ids import new_id
from app.chat.ports import (
    ClarificationConflict,
    ClarificationNotFound,
    ClarificationRecord,
    ClarificationStore,
    EvidenceChunk,
    Generator,
    GeneratorDraft,
    PiiFilter,
    PlannedQuery,
    Planner,
    PlannerOutput,
    RetrievalResult,
    Retriever,
    SourceAccess,
    Validator,
    ValidatorResult,
)
from app.chat.sessions.service import AssistantRecord, SessionService
from app.chat.stats import count_question
from app.chat.throttle import ChatRateLimiter, consume_daily_quota, refund_daily_quota
from app.core.errors import ApiError
from app.core.timestamps import format_iso_utc, utc_now

logger = logging.getLogger(__name__)

QUESTION_MAX: Final = 1000
SUPPLEMENT_MAX: Final = 500

MSG_OUT_OF_SCOPE: Final = "Câu hỏi nằm ngoài phạm vi tài liệu đã duyệt."
MSG_INSUFFICIENT: Final = "Tài liệu hiện có không nêu đủ căn cứ để trả lời câu hỏi này."
MSG_CONFLICT: Final = (
    "Các tài liệu hiện có mâu thuẫn hoặc không còn hiệu lực về nội dung này, "
    "nên chưa thể đưa ra kết luận."
)
MSG_NO_ACCESS: Final = "Không có nguồn nào bạn được phép xem để làm căn cứ cho câu trả lời."
MSG_UNAVAILABLE: Final = "Dịch vụ hỏi đáp tạm thời không khả dụng. Vui lòng thử lại sau."
MSG_CLARIFICATION_NOT_FOUND: Final = (
    "Mã làm rõ không tồn tại, đã dùng, đã hết hạn hoặc thuộc tài khoản khác."
)
MSG_CLARIFICATION_CONFLICT: Final = "Mã làm rõ đang được xử lý."

CONFLICT_REASONS: Final = frozenset({"wrong_version", "conflict", "conflicting_sources"})
MISSING_REASON: Final = "missing_evidence"


@dataclass(frozen=True)
class ChatTurn:
    """Yêu cầu POST /chat đã kiểm tra hình dạng. Đúng một trong hai dạng."""

    question: str | None = None
    clarification_id: str | None = None
    supplement: str | None = None
    session_id: str | None = None


@dataclass
class _Outcome:
    status: str
    message: str = ""
    answer: str = ""
    answer_id: str | None = None
    citations: list[dict[str, Any]] = field(default_factory=list)
    model: str | None = None
    clarification_id: str | None = None
    expires_at: datetime | None = None


class ChatOrchestrator:
    def __init__(
        self,
        *,
        planner: Planner,
        retriever: Retriever,
        generator: Generator,
        validator: Validator,
        clarifications: ClarificationStore,
        pii: PiiFilter,
        source_access: SourceAccess,
        db: DbRunner,
        rate_limiter: ChatRateLimiter,
        deadline_seconds: float,
        daily_quota: int,
        retention_days: int,
    ) -> None:
        self._planner = planner
        self._retriever = retriever
        self._generator = generator
        self._validator = validator
        self._clarifications = clarifications
        self._pii = pii
        self._source_access = source_access
        self._rate_limiter = rate_limiter
        self._deadline_seconds = deadline_seconds
        self._daily_quota = daily_quota
        self.db = db
        self.sessions = SessionService(source_access=source_access, retention_days=retention_days)
        self.feedback = FeedbackService(pii=pii)

    # ---- điểm vào --------------------------------------------------------

    async def handle(
        self, principal: AuthPrincipal, turn: ChatTurn, *, client_host: str
    ) -> dict[str, Any]:
        """Xử lý một lượt, trả body 200 (chưa có request_id)."""
        self._rate_limiter.enforce(client_host=client_host, user_id=principal.user_id)
        session_id = turn.session_id
        if session_id is not None:
            owned = session_id
            await self.db.run(
                lambda c: self.sessions.ensure_owned(c, user_id=principal.user_id, session_id=owned)
            )

        claimed: str | None = None
        history_question: str
        question: str
        if turn.clarification_id is not None:
            claimed = turn.clarification_id
            record = await self._claim(principal.user_id, claimed)
            supplement = self._pii.scrub(turn.supplement or "")
            history_question = supplement
            question = f"{record.question}\n{supplement}"
            session_id = session_id or record.session_id
        else:
            question = history_question = self._pii.scrub(turn.question or "")

        try:
            usage_date = await self.db.run(
                lambda c: consume_daily_quota(c, user_id=principal.user_id, limit=self._daily_quota)
            )
        except BaseException:
            if claimed is not None:
                await self._release(claimed)
            raise

        resolved_session = session_id or new_id("ses")
        deadline = Deadline(self._deadline_seconds)
        try:
            outcome = await self._run(principal, question, resolved_session, deadline)
        except BaseException as exc:
            if isinstance(exc, ApiError) and exc.status_code in (503, 504):
                await self._refund_quota(principal.user_id, usage_date)
            if claimed is not None:
                await self._release(claimed)
            raise
        if claimed is not None:
            await self._complete(claimed)
        await self._persist(principal, resolved_session, history_question, outcome)
        return self._body(resolved_session, outcome)

    async def _refund_quota(self, user_id: str, usage_date: date) -> None:
        """Hoàn quota khi lượt kết thúc bằng 503 hoặc 504; lỗi hoàn không che lỗi gốc."""
        try:
            await self.db.run(
                lambda c: refund_daily_quota(c, user_id=user_id, usage_date=usage_date)
            )
        except Exception as exc:
            logger.warning("Không hoàn được quota: %s", type(exc).__name__)

    # ---- làm rõ ----------------------------------------------------------

    async def _claim(self, user_id: str, clarification_id: str) -> ClarificationRecord:
        try:
            return await self._clarifications.claim(
                user_id=user_id, clarification_id=clarification_id
            )
        except ClarificationNotFound as exc:
            raise ApiError(404, "clarification_not_found", MSG_CLARIFICATION_NOT_FOUND) from exc
        except ClarificationConflict as exc:
            raise ApiError(409, "clarification_conflict", MSG_CLARIFICATION_CONFLICT) from exc

    async def _release(self, clarification_id: str) -> None:
        try:
            await self._clarifications.release(clarification_id)
        except Exception as exc:
            logger.warning("Không nhả được mã làm rõ: %s", type(exc).__name__)

    async def _complete(self, clarification_id: str) -> None:
        try:
            await self._clarifications.complete(clarification_id)
        except Exception as exc:
            logger.warning("Không đóng được mã làm rõ: %s", type(exc).__name__)

    # ---- đường chính -----------------------------------------------------

    async def _run(
        self, principal: AuthPrincipal, question: str, session_id: str, deadline: Deadline
    ) -> _Outcome:
        plan = await self._plan(principal, question, deadline)
        if plan is not None and not plan.in_scope:
            return _Outcome("refused", message=MSG_OUT_OF_SCOPE)
        if plan is not None and plan.clarification is not None and plan.clarification.required:
            return await self._clarify(principal, question, session_id, plan)

        queries = self._queries(plan, question)
        results = await self._retrieve_all(principal, queries, deadline, supplemental=False)
        supplemental_left = True
        if any(self._insufficient(result) for result in results):
            supplemental_left = False
            results = await self._retrieve_all(
                principal, queries, deadline, supplemental=True, previous=results
            )
            if any(self._insufficient(result) for result in results):
                return _Outcome("refused", message=MSG_INSUFFICIENT)

        regenerate_left = True
        repair_hint: str | None = None
        while True:
            draft = await self._generate(question, results, deadline, repair_hint)
            verdict = await self._validate(draft, results, deadline)
            if verdict.verdict == "error":
                raise ApiError(503, "service_unavailable", MSG_UNAVAILABLE)
            if verdict.verdict == "accepted":
                return await self._finish(principal, draft, verdict, results)
            if not regenerate_left:
                return self._refusal_for(verdict)
            regenerate_left = False
            repair_hint = verdict.reason or "rejected"
            if verdict.reason == MISSING_REASON and supplemental_left:
                supplemental_left = False
                results = await self._retrieve_all(principal, queries, deadline, supplemental=True)
                if any(self._insufficient(result) for result in results):
                    return _Outcome("refused", message=MSG_INSUFFICIENT)

    async def _plan(
        self, principal: AuthPrincipal, question: str, deadline: Deadline
    ) -> PlannerOutput | None:
        """Planner lỗi thì trả None để rơi về câu gốc. Hết hạn thì 504 vẫn đi lên."""
        try:
            return await deadline.run(
                lambda: self._planner.plan(
                    question, role=principal.role, cohort=principal.cohort, deadline=deadline
                )
            )
        except ApiError:
            raise
        except Exception as exc:
            logger.warning("Planner lỗi, dùng câu gốc: %s", type(exc).__name__)
            return None

    def _queries(self, plan: PlannerOutput | None, question: str) -> list[PlannedQuery]:
        if plan is None or plan.fallback_to_original or not plan.plan_valid or not plan.queries:
            return [PlannedQuery(query_id="q1", text=question)]
        return list(plan.queries)

    async def _clarify(
        self, principal: AuthPrincipal, question: str, session_id: str, plan: PlannerOutput
    ) -> _Outcome:
        clarification = plan.clarification
        assert clarification is not None
        message = clarification.question or "Bạn vui lòng bổ sung thêm thông tin."
        try:
            ticket = await self._clarifications.create(
                user_id=principal.user_id,
                session_id=session_id,
                question=question,
                field=clarification.field,
                message=message,
            )
        except Exception as exc:
            logger.warning("Không tạo được mã làm rõ: %s", type(exc).__name__)
            raise ApiError(503, "service_unavailable", MSG_UNAVAILABLE) from exc
        return _Outcome(
            "clarification_required",
            message=message,
            clarification_id=ticket.clarification_id,
            expires_at=ticket.expires_at,
        )

    @staticmethod
    def _insufficient(result: RetrievalResult) -> bool:
        return result.insufficient_evidence or not result.candidates

    async def _retrieve_all(
        self,
        principal: AuthPrincipal,
        queries: Sequence[PlannedQuery],
        deadline: Deadline,
        *,
        supplemental: bool,
        previous: Sequence[RetrievalResult] | None = None,
    ) -> list[RetrievalResult]:
        """Truy xuất các truy vấn con song song.

        Có previous thì chỉ gọi lại truy vấn còn thiếu bằng chứng, giữ kết quả đã đủ.
        """

        async def one(index: int) -> RetrievalResult:
            if previous is not None and not self._insufficient(previous[index]) and supplemental:
                return previous[index]
            query = queries[index]
            return await self._retriever.retrieve(
                query.text,
                role=principal.role,
                cohort=query.cohort or principal.cohort,
                supplemental=supplemental,
                deadline=deadline,
            )

        async def gather() -> list[RetrievalResult]:
            return list(await asyncio.gather(*(one(i) for i in range(len(queries)))))

        return await self._model_call(deadline, gather)

    async def _generate(
        self,
        question: str,
        results: Sequence[RetrievalResult],
        deadline: Deadline,
        repair_hint: str | None,
    ) -> GeneratorDraft:
        return await self._model_call(
            deadline,
            lambda: self._generator.generate(
                question, results, deadline=deadline, repair_hint=repair_hint
            ),
        )

    async def _validate(
        self, draft: GeneratorDraft, results: Sequence[RetrievalResult], deadline: Deadline
    ) -> ValidatorResult:
        return await self._model_call(
            deadline, lambda: self._validator.validate(draft, results, deadline=deadline)
        )

    async def _model_call[T](self, deadline: Deadline, factory: Callable[[], Awaitable[T]]) -> T:
        """Chạy một bước dưới deadline. Lỗi không phải ApiError thành 503, không lộ chi tiết."""
        try:
            return await deadline.run(factory)
        except ApiError:
            raise
        except Exception as exc:
            logger.warning("Bước mô hình lỗi: %s", type(exc).__name__)
            raise ApiError(503, "service_unavailable", MSG_UNAVAILABLE) from exc

    def _refusal_for(self, verdict: ValidatorResult) -> _Outcome:
        if verdict.reason in CONFLICT_REASONS:
            return _Outcome("refused", message=MSG_CONFLICT)
        return _Outcome("refused", message=MSG_INSUFFICIENT)

    # ---- trích dẫn và kiểm lại quyền ------------------------------------

    async def _finish(
        self,
        principal: AuthPrincipal,
        draft: GeneratorDraft,
        verdict: ValidatorResult,
        results: Sequence[RetrievalResult],
    ) -> _Outcome:
        citations = self._build_citations(verdict, results)
        allowed = await self.db.run(
            lambda connection: [
                citation
                for citation, chunk in citations
                if role_meets(principal.role, chunk.access_role)
                and (
                    chunk.file_url is None
                    or self._source_access.can_open(connection, chunk.file_url, principal.role)
                )
            ]
        )
        if not allowed:
            return _Outcome("refused", message=MSG_NO_ACCESS)
        return _Outcome(
            "answered",
            answer=verdict.answer_markdown or draft.answer_markdown,
            answer_id=new_id("ans"),
            citations=allowed,
            model=draft.model,
        )

    @staticmethod
    def _build_citations(
        verdict: ValidatorResult, results: Sequence[RetrievalResult]
    ) -> list[tuple[dict[str, Any], EvidenceChunk]]:
        by_chunk = {c.chunk_id: c for result in results for c in result.candidates}
        built: list[tuple[dict[str, Any], EvidenceChunk]] = []
        seen: set[str] = set()
        for claim in verdict.claims:
            if not claim.supported:
                continue
            for index, chunk_id in enumerate(claim.chunk_ids):
                chunk = by_chunk.get(chunk_id)
                if chunk is None or chunk_id in seen:
                    continue
                seen.add(chunk_id)
                citation_id = (
                    claim.citation_ids[index]
                    if index < len(claim.citation_ids)
                    else f"cit_{chunk_id}"
                )
                built.append(
                    (
                        {
                            "citation_id": citation_id,
                            "doc_id": chunk.doc_id,
                            "version": chunk.version,
                            "chunk_id": chunk.chunk_id,
                            "title": chunk.title,
                            "effective_date": chunk.effective_date,
                            "expires_on": chunk.expires_on,
                            "excerpt": chunk.excerpt,
                            "location": {
                                "page": chunk.location.get("page"),
                                "section": chunk.location.get("section"),
                            },
                            "file_url": chunk.file_url,
                        },
                        chunk,
                    )
                )
        return built

    # ---- ghi lịch sử, bộ đếm, dựng phản hồi ------------------------------

    async def _persist(
        self, principal: AuthPrincipal, session_id: str, question: str, outcome: _Outcome
    ) -> None:
        """Ghi lịch sử rồi tăng bộ đếm. Lỗi ở đây chỉ ghi log, phản hồi vẫn được trả."""
        record = AssistantRecord(
            status=outcome.status,
            content=outcome.answer if outcome.status == "answered" else outcome.message,
            answer_id=outcome.answer_id,
            citations=outcome.citations if outcome.status == "answered" else None,
            model=outcome.model,
        )
        now = utc_now()
        try:
            await self.db.run(
                lambda c: self.sessions.record_turn(
                    c,
                    user_id=principal.user_id,
                    session_id=session_id,
                    question=question,
                    assistant=record,
                    now=now,
                )
            )
        except Exception as exc:
            logger.error("Không ghi được lịch sử phiên: %s", type(exc).__name__)
        try:
            await self.db.run(count_question)
        except Exception as exc:
            logger.error("Không tăng được bộ đếm lượt hỏi: %s", type(exc).__name__)

    @staticmethod
    def _body(session_id: str, outcome: _Outcome) -> dict[str, Any]:
        if outcome.status == "answered":
            return {
                "status": "answered",
                "session_id": session_id,
                "answer_id": outcome.answer_id,
                "answer": outcome.answer,
                "citations": outcome.citations,
            }
        if outcome.status == "clarification_required":
            assert outcome.expires_at is not None
            return {
                "status": "clarification_required",
                "session_id": session_id,
                "clarification_id": outcome.clarification_id,
                "message": outcome.message,
                "expires_at": format_iso_utc(outcome.expires_at),
            }
        return {"status": "refused", "session_id": session_id, "message": outcome.message}
