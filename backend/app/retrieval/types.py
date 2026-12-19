"""Kiểu dữ liệu kết quả truy xuất, khớp hợp đồng chat.internal.retrieval_result."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

EXCERPT_LIMIT = 300


def make_excerpt(text: str, limit: int = EXCERPT_LIMIT) -> str:
    """Đoạn trích ngắn cho trích dẫn, cắt ở ranh giới từ và thêm dấu ba chấm."""
    flat = " ".join(text.split())
    if len(flat) <= limit:
        return flat
    cut = flat[:limit]
    boundary = cut.rfind(" ")
    if boundary > limit // 2:
        cut = cut[:boundary]
    return cut.rstrip(" ,;:.") + "…"


@dataclass(frozen=True)
class Scores:
    """Điểm từng giai đoạn; None khi giai đoạn đó không trả chunk này."""

    dense: float | None
    bm25: float | None
    rrf: float
    rerank: float

    def as_payload(self) -> dict[str, Any]:
        return {"dense": self.dense, "bm25": self.bm25, "rrf": self.rrf, "rerank": self.rerank}


@dataclass(frozen=True)
class Candidate:
    """Một chunk ứng viên làm nguồn. `text` là nội dung đầy đủ, không nằm trong payload."""

    chunk_id: str
    version_id: str
    doc_id: str
    version: str
    title: str
    access_role: str
    group_context_enabled: bool
    doc_context_enabled: bool
    text: str
    page: int | None
    section: str | None
    paragraph: int | None
    effective_date: date | None
    expires_on: date | None
    file_url: str | None
    scores: Scores

    @property
    def excerpt(self) -> str:
        return make_excerpt(self.text)

    @property
    def location(self) -> dict[str, Any]:
        found: dict[str, Any] = {}
        if self.page is not None:
            found["page"] = self.page
        if self.section:
            found["section"] = self.section
        if self.paragraph is not None:
            found["paragraph"] = self.paragraph
        return found

    def as_payload(self) -> dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "version_id": self.version_id,
            "doc_id": self.doc_id,
            "version": self.version,
            "title": self.title,
            "access_role": self.access_role,
            "group_context_enabled": self.group_context_enabled,
            "doc_context_enabled": self.doc_context_enabled,
            "excerpt": self.excerpt,
            "location": self.location,
            "effective_date": None
            if self.effective_date is None
            else self.effective_date.isoformat(),
            "expires_on": None if self.expires_on is None else self.expires_on.isoformat(),
            "file_url": self.file_url,
            "scores": self.scores.as_payload(),
        }


@dataclass(frozen=True)
class RetrievalResult:
    query: str
    requester_role: str
    cohort: str | None
    version_ids: tuple[str, ...]
    candidates: tuple[Candidate, ...]
    top_score: float | None
    supplemental_round_used: bool
    insufficient_evidence: bool

    def as_payload(self) -> dict[str, Any]:
        """Dạng JSON của hợp đồng; không chứa văn bản đầy đủ của chunk."""
        return {
            "query": self.query,
            "requester_role": self.requester_role,
            "cohort": self.cohort,
            "version_ids": list(self.version_ids),
            "candidates": [item.as_payload() for item in self.candidates],
            "top_score": self.top_score,
            "supplemental_round_used": self.supplemental_round_used,
            "insufficient_evidence": self.insufficient_evidence,
        }
