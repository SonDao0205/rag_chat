"""Kết quả Validator theo hợp đồng chat.internal.validator_result, kèm danh sách trích dẫn."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Final

ACCEPTED: Final = "accepted"
REJECTED: Final = "rejected"
ERROR: Final = "error"

MISSING_EVIDENCE: Final = "missing_evidence"
WRONG_VERSION: Final = "wrong_version"
CONFLICTING_SOURCES: Final = "conflicting_sources"
UNSUPPORTED_CLAIM: Final = "unsupported_claim"
VALIDATOR_UNAVAILABLE: Final = "validator_unavailable"

REJECT_REASONS: Final = (MISSING_EVIDENCE, WRONG_VERSION, CONFLICTING_SOURCES, UNSUPPORTED_CLAIM)

# Lý do cấp claim do backend viết, không lặp nội dung bản nháp hay lời mô hình.
CLAIM_REASON_TEXT: Final = {
    MISSING_EVIDENCE: "Đoạn nguồn không đủ căn cứ cho khẳng định này.",
    WRONG_VERSION: "Trích dẫn trỏ tới phiên bản không còn áp dụng.",
    CONFLICTING_SOURCES: "Các nguồn mâu thuẫn nhau về khẳng định này.",
    UNSUPPORTED_CLAIM: "Khẳng định hoặc mã trích dẫn không khớp với đoạn nguồn.",
}


@dataclass(frozen=True)
class ClaimVerdict:
    claim_id: str
    supported: bool
    citation_ids: tuple[str, ...]
    chunk_ids: tuple[str, ...]
    reason: str | None = None

    def as_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "claim_id": self.claim_id,
            "supported": self.supported,
            "citation_ids": list(self.citation_ids),
            "chunk_ids": list(self.chunk_ids),
        }
        if self.reason is not None:
            payload["reason"] = self.reason
        return payload


@dataclass(frozen=True)
class Citation:
    """Trích dẫn trả cho người dùng; dựng từ metadata của phiên bản trong PostgreSQL."""

    citation_id: str
    doc_id: str
    version: str
    chunk_id: str
    title: str
    effective_date: date | None
    expires_on: date | None
    excerpt: str
    location: dict[str, Any]
    file_url: str | None

    def as_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "citation_id": self.citation_id,
            "doc_id": self.doc_id,
            "version": self.version,
            "chunk_id": self.chunk_id,
            "title": self.title,
            "effective_date": None
            if self.effective_date is None
            else self.effective_date.isoformat(),
            "excerpt": self.excerpt,
            "location": dict(self.location),
        }
        if self.expires_on is not None:
            payload["expires_on"] = self.expires_on.isoformat()
        if self.file_url is not None:
            payload["file_url"] = self.file_url
        return payload


@dataclass(frozen=True)
class ValidationResult:
    """`citations` chỉ có khi `verdict == accepted`; không lặp lại nội dung bản nháp."""

    draft_id: str
    verdict: str
    reason: str | None
    claims: tuple[ClaimVerdict, ...]
    score: float | None
    threshold: float
    citations: tuple[Citation, ...] = ()

    @property
    def accepted(self) -> bool:
        return self.verdict == ACCEPTED

    def as_payload(self) -> dict[str, Any]:
        """Dạng hợp đồng chat.internal.validator_result (không gồm trích dẫn)."""
        payload: dict[str, Any] = {"draft_id": self.draft_id, "verdict": self.verdict}
        if self.reason is not None:
            payload["reason"] = self.reason
        payload["claims"] = [claim.as_payload() for claim in self.claims]
        payload["score"] = self.score
        payload["threshold"] = self.threshold
        return payload
