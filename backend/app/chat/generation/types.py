"""Bản nháp của Generator theo hợp đồng chat.internal.generator_draft."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Claim:
    claim_id: str
    text: str
    citation_ids: tuple[str, ...]


@dataclass(frozen=True)
class GeneratorDraft:
    """`citation_chunks` ánh xạ mã trích dẫn (`cit_01`) sang chunk_id; chỉ dùng nội bộ."""

    draft_id: str
    answer_markdown: str
    claims: tuple[Claim, ...]
    context_chunk_ids: tuple[str, ...]
    model: str
    generated_at: str
    citation_chunks: dict[str, str]

    def as_payload(self) -> dict[str, Any]:
        return {
            "draft_id": self.draft_id,
            "answer_markdown": self.answer_markdown,
            "claims": [
                {
                    "claim_id": claim.claim_id,
                    "text": claim.text,
                    "citation_ids": list(claim.citation_ids),
                }
                for claim in self.claims
            ],
            "context_chunk_ids": list(self.context_chunk_ids),
            "model": self.model,
            "generated_at": self.generated_at,
        }
