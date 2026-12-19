"""Generator (P3-D): sinh bản nháp có trích dẫn từ các đoạn nguồn đã truy xuất."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from app.chat.generation import errors
from app.chat.generation.errors import DraftFormatError
from app.chat.generation.numbers import missing_numbers
from app.chat.generation.ports import ModelPort
from app.chat.generation.prompts import build_messages
from app.chat.generation.types import Claim, GeneratorDraft
from app.retrieval.types import Candidate

MAX_SOURCES = 5
_INLINE = re.compile(r"\[(\d+(?:\s*[,;]\s*\d+)*)\]")
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
_JSON_MODE: Mapping[str, str] = {"type": "json_object"}


def citation_id(number: int) -> str:
    """Mã trích dẫn nội bộ cho nguồn thứ `number` (từ 1)."""
    return f"cit_{number:02d}"


class Generator:
    """Gọi vai `generator` và chuẩn hóa phản hồi thành bản nháp đã kiểm định dạng.

    Lỗi mô hình (`ModelCallError`) đi thẳng lên điều phối; phản hồi sai dạng ném
    `DraftFormatError` để điều phối quyết định sinh lại trong ngân sách.
    """

    def __init__(
        self,
        model: ModelPort,
        *,
        model_label: str,
        max_sources: int = MAX_SOURCES,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if max_sources <= 0:
            raise ValueError("max_sources phải lớn hơn 0")
        self._model = model
        self._label = model_label
        self._max_sources = max_sources
        self._clock = clock or (lambda: datetime.now(UTC))

    async def generate(
        self,
        question: str,
        candidates: Sequence[Candidate],
        *,
        deadline: float | None = None,
    ) -> GeneratorDraft:
        sources = list(candidates)[: self._max_sources]
        if not sources:
            raise ValueError("Generator cần ít nhất một đoạn nguồn")
        reply = await self._model.complete(
            "generator",
            build_messages(question, sources),
            response_format=_JSON_MODE,
            deadline=deadline,
        )
        return self.normalize(reply.content, sources)

    def normalize(self, raw: str, sources: Sequence[Candidate]) -> GeneratorDraft:
        """Chuyển phản hồi thô thành bản nháp; ném `DraftFormatError` khi vi phạm."""
        data = _parse(raw)
        answer = data.get("answer")
        if not isinstance(answer, str) or not answer.strip():
            raise DraftFormatError(errors.EMPTY_ANSWER)
        raw_claims = data.get("claims")
        if not isinstance(raw_claims, list) or not raw_claims:
            raise DraftFormatError(errors.NO_CLAIMS)

        total = len(sources)
        inline = _markers(answer)
        if not inline:
            raise DraftFormatError(errors.MISSING_INLINE_CITATION)
        if any(not 1 <= number <= total for number in inline):
            raise DraftFormatError(errors.UNKNOWN_CITATION, "mã trong câu trả lời")

        claims: list[Claim] = []
        for index, item in enumerate(raw_claims, start=1):
            claims.append(self._claim(index, item, sources))

        citation_chunks = {citation_id(n): sources[n - 1].chunk_id for n in range(1, total + 1)}
        return GeneratorDraft(
            draft_id=f"draft_{uuid4().hex[:16]}",
            answer_markdown=answer.strip(),
            claims=tuple(claims),
            context_chunk_ids=tuple(item.chunk_id for item in sources),
            model=self._label,
            generated_at=self._clock().astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            citation_chunks=citation_chunks,
        )

    @staticmethod
    def _claim(index: int, item: Any, sources: Sequence[Candidate]) -> Claim:
        if not isinstance(item, dict):
            raise DraftFormatError(errors.MALFORMED_JSON, "claim không phải đối tượng")
        text = item.get("text")
        if not isinstance(text, str) or not text.strip():
            raise DraftFormatError(errors.MALFORMED_JSON, "claim thiếu text")
        numbers = _source_numbers(item.get("sources"))
        if not numbers:
            raise DraftFormatError(errors.UNCITED_CLAIM)
        if any(not 1 <= number <= len(sources) for number in numbers):
            raise DraftFormatError(errors.UNKNOWN_CITATION, "mã trong claim")
        if missing_numbers(text, (sources[n - 1].text for n in numbers)):
            raise DraftFormatError(errors.UNSUPPORTED_NUMBER)
        return Claim(
            claim_id=f"claim_{index:02d}",
            text=text.strip(),
            citation_ids=tuple(citation_id(n) for n in numbers),
        )


def _parse(raw: str) -> dict[str, Any]:
    text = _FENCE.sub("", raw.strip())
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise DraftFormatError(errors.MALFORMED_JSON) from exc
    if not isinstance(data, dict):
        raise DraftFormatError(errors.MALFORMED_JSON, "không phải đối tượng")
    return data


def _markers(answer: str) -> list[int]:
    found: list[int] = []
    for match in _INLINE.finditer(answer):
        found.extend(int(part) for part in re.split(r"[,;]", match.group(1)))
    return found


def _source_numbers(value: Any) -> list[int]:
    if not isinstance(value, list):
        return []
    numbers: list[int] = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, int):
            raise DraftFormatError(errors.UNKNOWN_CITATION, "mã không phải số")
        if item not in numbers:
            numbers.append(item)
    return numbers
