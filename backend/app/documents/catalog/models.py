"""Kiểu dữ liệu của danh mục tài liệu, độc lập với tầng HTTP."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

ACCESS_ROLES = ("student", "lecturer", "admin")
DOCUMENT_FORMATS = ("pdf", "docx", "txt")


@dataclass(frozen=True)
class GroupRecord:
    group_id: str
    name: str
    context_enabled: bool
    document_count: int
    context_document_count: int
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class DocumentRecord:
    doc_id: str
    title: str
    issuer: str
    group_id: str
    group_name: str
    group_context_enabled: bool
    access_role: str
    context_enabled: bool
    format: str
    updated_at: datetime


@dataclass(frozen=True)
class VersionRecord:
    """Một phiên bản kèm cờ của tài liệu và nhóm, đủ để chọn bản đủ điều kiện."""

    version_id: str
    doc_id: str
    version: str
    title: str
    issuer: str
    cohorts: tuple[str, ...]
    effective_date: date
    expires_on: date | None
    publish_status: str
    file_hash: str
    file_path: str | None
    source_note: str | None
    created_at: datetime
    updated_at: datetime
    job_id: str | None = None
    access_role: str = "student"
    context_enabled: bool = True
    group_context_enabled: bool = True
    group_id: str = ""


@dataclass(frozen=True)
class ChunkRecord:
    """Chunk đọc từ PostgreSQL theo hợp đồng chat.internal.chunk."""

    chunk_id: str
    version_id: str
    doc_id: str
    version: str
    chunk_index: int
    text: str
    page: int | None
    section: str | None
    paragraph: int | None
    token_count: int
    table: dict[str, object] | None = None
    group_id: str = ""
    group_context_enabled: bool = True
    doc_context_enabled: bool = True
    access_role: str = "student"
    cohorts: tuple[str, ...] = field(default_factory=tuple)
    effective_date: date | None = None
    expires_on: date | None = None

    def as_payload(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "chunk_id": self.chunk_id,
            "version_id": self.version_id,
            "doc_id": self.doc_id,
            "version": self.version,
            "chunk_index": self.chunk_index,
            "text": self.text,
            "location": {
                "page": self.page,
                "section": self.section,
                "paragraph": self.paragraph,
            },
            "token_count": self.token_count,
        }
        if self.table is not None:
            payload["table"] = self.table
        payload.update(
            {
                "group_id": self.group_id,
                "group_context_enabled": self.group_context_enabled,
                "doc_context_enabled": self.doc_context_enabled,
                "access_role": self.access_role,
                "cohorts": list(self.cohorts),
                "effective_date": self.effective_date.isoformat() if self.effective_date else None,
                "expires_on": self.expires_on.isoformat() if self.expires_on else None,
            }
        )
        return payload


class CatalogError(Exception):
    """Lỗi nghiệp vụ của danh mục. Tầng HTTP đổi sang ApiError theo hợp đồng."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
