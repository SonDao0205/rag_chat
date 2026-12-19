"""Validator (P3-E): tầng quy tắc rồi tầng mô hình; chỉ chấp nhận khi mọi claim có căn cứ."""

from __future__ import annotations

import asyncio
import json
import math
import re
import time
from collections.abc import Mapping
from datetime import date
from typing import Any

from app.chat.generation.ports import ModelCallError, ModelPort
from app.chat.generation.types import GeneratorDraft
from app.chat.verification import types as t
from app.chat.verification.citations import build_citations
from app.chat.verification.prompts import build_messages
from app.chat.verification.rules import RuleOutcome, answer_numbers_unsupported, check_claims
from app.chat.verification.types import ClaimVerdict, ValidationResult
from app.retrieval.types import RetrievalResult

_JSON_MODE: Mapping[str, str] = {"type": "json_object"}
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
_ISSUES = {"none", *t.REJECT_REASONS}
# Thứ tự ưu tiên khi nhiều claim hỏng vì các lý do khác nhau.
_PRIORITY = (t.WRONG_VERSION, t.CONFLICTING_SOURCES, t.UNSUPPORTED_CLAIM, t.MISSING_EVIDENCE)


class _BadReply(Exception):
    """Phản hồi của mô hình kiểm chứng không dùng được."""


class Validator:
    """Kiểm chứng bản nháp so với dữ liệu truy xuất.

    `threshold` là τ2 (`Settings.validator_tau2`). `deadline` là mốc `time.monotonic()`
    của cả lượt hỏi; hết hạn hoặc mô hình lỗi cho `verdict="error"`, không bao giờ cho
    `accepted`. Kết quả rejected hoặc error không chứa nội dung bản nháp.
    """

    def __init__(self, model: ModelPort, *, threshold: float) -> None:
        self._model = model
        self._threshold = threshold

    async def validate(
        self,
        draft: GeneratorDraft,
        retrieval: RetrievalResult,
        *,
        deadline: float | None = None,
        today: date | None = None,
    ) -> ValidationResult:
        outcomes = check_claims(draft, retrieval, today=today)
        failures = [o.failure for o in outcomes if o.failure is not None]
        if failures:
            return self._rejected(draft, outcomes, _top_reason(failures), score=None, flags={})
        if answer_numbers_unsupported(draft, retrieval):
            return self._rejected(draft, outcomes, t.UNSUPPORTED_CLAIM, score=None, flags={})

        try:
            verdicts, score = await self._ask_model(draft, retrieval, outcomes, deadline)
        except (ModelCallError, TimeoutError, _BadReply):
            return ValidationResult(
                draft_id=draft.draft_id,
                verdict=t.ERROR,
                reason=t.VALIDATOR_UNAVAILABLE,
                claims=(),
                score=None,
                threshold=self._threshold,
            )

        flags = {
            claim_id: issue
            for claim_id, (supported, issue) in verdicts.items()
            if not supported or issue != "none"
        }
        if flags:
            reason = _top_reason([_flag_reason(issue) for issue in flags.values()])
            return self._rejected(draft, outcomes, reason, score=score, flags=flags)
        if score < self._threshold:
            return self._rejected(draft, outcomes, t.MISSING_EVIDENCE, score=score, flags={})
        return ValidationResult(
            draft_id=draft.draft_id,
            verdict=t.ACCEPTED,
            reason=None,
            claims=tuple(
                ClaimVerdict(o.claim.claim_id, True, o.claim.citation_ids, o.chunk_ids)
                for o in outcomes
            ),
            score=score,
            threshold=self._threshold,
            citations=build_citations(draft, retrieval),
        )

    async def _ask_model(
        self,
        draft: GeneratorDraft,
        retrieval: RetrievalResult,
        outcomes: list[RuleOutcome],
        deadline: float | None,
    ) -> tuple[dict[str, tuple[bool, str]], float]:
        call = self._model.complete(
            "validator",
            build_messages(draft, retrieval, outcomes),
            response_format=_JSON_MODE,
            deadline=deadline,
        )
        if deadline is None:
            reply = await call
        else:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                call.close()
                raise TimeoutError
            reply = await asyncio.wait_for(call, timeout=remaining)
        return _parse(reply.content, [o.claim.claim_id for o in outcomes])

    def _rejected(
        self,
        draft: GeneratorDraft,
        outcomes: list[RuleOutcome],
        reason: str,
        *,
        score: float | None,
        flags: dict[str, str],
    ) -> ValidationResult:
        claims: list[ClaimVerdict] = []
        for outcome in outcomes:
            failure = outcome.failure
            if failure is None and outcome.claim.claim_id in flags:
                failure = _flag_reason(flags[outcome.claim.claim_id])
            claims.append(
                ClaimVerdict(
                    claim_id=outcome.claim.claim_id,
                    supported=failure is None,
                    citation_ids=outcome.claim.citation_ids,
                    chunk_ids=outcome.chunk_ids,
                    reason=None if failure is None else t.CLAIM_REASON_TEXT[failure],
                )
            )
        return ValidationResult(
            draft_id=draft.draft_id,
            verdict=t.REJECTED,
            reason=reason,
            claims=tuple(claims),
            score=score,
            threshold=self._threshold,
        )


def _flag_reason(issue: str) -> str:
    return t.MISSING_EVIDENCE if issue == "none" else issue


def _top_reason(reasons: list[str]) -> str:
    for candidate in _PRIORITY:
        if candidate in reasons:
            return candidate
    return t.UNSUPPORTED_CLAIM


def _parse(raw: str, claim_ids: list[str]) -> tuple[dict[str, tuple[bool, str]], float]:
    try:
        data: Any = json.loads(_FENCE.sub("", raw.strip()))
    except json.JSONDecodeError as exc:
        raise _BadReply from exc
    if not isinstance(data, dict) or not isinstance(data.get("claims"), list):
        raise _BadReply
    score = data.get("score")
    if isinstance(score, bool) or not isinstance(score, int | float) or not math.isfinite(score):
        raise _BadReply
    if not 0 <= score <= 1:
        raise _BadReply
    verdicts: dict[str, tuple[bool, str]] = {}
    for item in data["claims"]:
        if not isinstance(item, dict):
            raise _BadReply
        claim_id, supported = item.get("claim_id"), item.get("supported")
        issue = item.get("issue", "none")
        if not isinstance(claim_id, str) or not isinstance(supported, bool) or issue not in _ISSUES:
            raise _BadReply
        verdicts[claim_id] = (supported, str(issue))
    if set(verdicts) != set(claim_ids):
        raise _BadReply
    return verdicts, float(score)
