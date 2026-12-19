"""Dựng trích dẫn cho bản nháp đã đạt từ metadata của lượt truy xuất (nguồn PostgreSQL)."""

from __future__ import annotations

import re

from app.chat.generation.generator import citation_id
from app.chat.generation.types import GeneratorDraft
from app.chat.verification.types import Citation
from app.retrieval.types import RetrievalResult

_INLINE = re.compile(r"\[(\d+(?:\s*[,;]\s*\d+)*)\]")


def build_citations(draft: GeneratorDraft, retrieval: RetrievalResult) -> tuple[Citation, ...]:
    """Trích dẫn của mọi mã được claim hoặc câu trả lời dùng, theo thứ tự mã tăng dần."""
    wanted: set[str] = {cit for claim in draft.claims for cit in claim.citation_ids}
    for match in _INLINE.finditer(draft.answer_markdown):
        for part in re.split(r"[,;]", match.group(1)):
            wanted.add(citation_id(int(part)))
    by_chunk = {item.chunk_id: item for item in retrieval.candidates}
    built: list[Citation] = []
    for cit in sorted(wanted):
        chunk_id = draft.citation_chunks.get(cit)
        item = None if chunk_id is None else by_chunk.get(chunk_id)
        if item is None:
            continue
        built.append(
            Citation(
                citation_id=cit,
                doc_id=item.doc_id,
                version=item.version,
                chunk_id=item.chunk_id,
                title=item.title,
                effective_date=item.effective_date,
                expires_on=item.expires_on,
                excerpt=item.excerpt,
                location=item.location,
                file_url=item.file_url,
            )
        )
    return tuple(built)
