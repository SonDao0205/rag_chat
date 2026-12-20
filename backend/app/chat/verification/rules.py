"""Tầng quy tắc của Validator: không gọi mô hình, kết luận tất định từ dữ liệu truy xuất."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.chat.generation.numbers import missing_numbers
from app.chat.generation.types import Claim, GeneratorDraft
from app.chat.verification.types import UNSUPPORTED_CLAIM, WRONG_VERSION
from app.retrieval.types import Candidate, RetrievalResult


@dataclass(frozen=True)
class RuleOutcome:
    """Kết quả quy tắc cho một claim. `failure` là mã lý do hoặc None khi đạt."""

    claim: Claim
    chunk_ids: tuple[str, ...]
    failure: str | None


def check_claims(
    draft: GeneratorDraft, retrieval: RetrievalResult, *, today: date | None = None
) -> list[RuleOutcome]:
    """Mã trích dẫn hợp lệ, đúng phiên bản hiện hành của lượt truy xuất, số liệu có căn cứ."""
    by_chunk = {item.chunk_id: item for item in retrieval.candidates}
    current_versions = set(retrieval.version_ids)
    context = set(draft.context_chunk_ids)
    return [
        _check(claim, draft, by_chunk, current_versions, context, today) for claim in draft.claims
    ]


def answer_numbers_unsupported(draft: GeneratorDraft, retrieval: RetrievalResult) -> bool:
    """Câu trả lời chứa số không có ở bất kỳ đoạn nguồn nào được cấp cho Generator."""
    context = set(draft.context_chunk_ids)
    texts = [item.text for item in retrieval.candidates if item.chunk_id in context]
    return bool(missing_numbers(draft.answer_markdown, texts))


def _check(
    claim: Claim,
    draft: GeneratorDraft,
    by_chunk: dict[str, Candidate],
    current_versions: set[str],
    context: set[str],
    today: date | None,
) -> RuleOutcome:
    chunk_ids: list[str] = []
    for cit in claim.citation_ids:
        chunk_id = draft.citation_chunks.get(cit)
        if chunk_id is None or chunk_id not in context:
            return RuleOutcome(claim, tuple(chunk_ids), UNSUPPORTED_CLAIM)
        chunk_ids.append(chunk_id)
    if not chunk_ids:
        return RuleOutcome(claim, (), UNSUPPORTED_CLAIM)

    cited: list[Candidate] = []
    for chunk_id in chunk_ids:
        item = by_chunk.get(chunk_id)
        if item is None or item.version_id not in current_versions:
            return RuleOutcome(claim, tuple(chunk_ids), WRONG_VERSION)
        if today is not None and item.expires_on is not None and item.expires_on <= today:
            return RuleOutcome(claim, tuple(chunk_ids), WRONG_VERSION)
        cited.append(item)

    if missing_numbers(claim.text, (item.text for item in cited)):
        return RuleOutcome(claim, tuple(chunk_ids), UNSUPPORTED_CLAIM)
    return RuleOutcome(claim, tuple(chunk_ids), None)
