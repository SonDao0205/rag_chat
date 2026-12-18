"""Kiểu dữ liệu của parser: khối trích xuất và chunk theo hợp đồng chat.internal.chunk."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any, Literal

FileFormat = Literal["pdf", "docx", "txt"]


def version_id_for(doc_id: str, version: str) -> str:
    """Mã phiên bản ổn định theo cặp (doc_id, version)."""
    digest = hashlib.sha256(f"{doc_id}\x00{version}".encode()).hexdigest()[:20]
    return f"ver_{digest}"


def chunk_id_for(version_id: str, chunk_index: int, text: str) -> str:
    """Mã chunk ổn định: nạp lại cùng nội dung ra cùng mã."""
    digest = hashlib.sha256(f"{version_id}\x00{chunk_index}\x00{text}".encode()).hexdigest()[:24]
    return f"chk_{digest}"


@dataclass(frozen=True)
class TextBlock:
    """Một đoạn văn bản gồm các dòng đã chuẩn hóa."""

    lines: tuple[str, ...]
    page: int | None = None


@dataclass(frozen=True)
class TableBlock:
    """Bảng có dòng tiêu đề, kèm tên bảng, đơn vị và chú thích đã gắn."""

    header: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    page: int | None = None
    caption: str | None = None
    unit: str | None = None
    notes: tuple[str, ...] = ()


Block = TextBlock | TableBlock


@dataclass(frozen=True)
class ExtractedDocument:
    file_format: FileFormat
    blocks: tuple[Block, ...]
    page_count: int | None = None


@dataclass(frozen=True)
class ChunkMeta:
    """Metadata cấp tài liệu và phiên bản, gắn vào mọi chunk (nguồn: P2-D)."""

    doc_id: str
    version: str
    group_id: str
    access_role: str
    effective_date: str
    group_context_enabled: bool = True
    doc_context_enabled: bool = True
    cohorts: tuple[str, ...] = ()
    expires_on: str | None = None
    version_id: str | None = None

    @property
    def resolved_version_id(self) -> str:
        return self.version_id or version_id_for(self.doc_id, self.version)


@dataclass(frozen=True)
class Location:
    page: int | None
    section: str | None
    paragraph: int | None


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    version_id: str
    doc_id: str
    version: str
    chunk_index: int
    text: str
    location: Location
    token_count: int
    group_id: str
    group_context_enabled: bool
    doc_context_enabled: bool
    access_role: str
    cohorts: tuple[str, ...]
    effective_date: str
    expires_on: str | None
    table: dict[str, Any] | None = None

    def as_payload(self) -> dict[str, Any]:
        """Dạng JSON của hợp đồng chat.internal.chunk."""
        payload: dict[str, Any] = {
            "chunk_id": self.chunk_id,
            "version_id": self.version_id,
            "doc_id": self.doc_id,
            "version": self.version,
            "chunk_index": self.chunk_index,
            "text": self.text,
            "location": {
                "page": self.location.page,
                "section": self.location.section,
                "paragraph": self.location.paragraph,
            },
            "token_count": self.token_count,
        }
        if self.table is not None:
            payload["table"] = self.table
        payload.update(
            group_id=self.group_id,
            group_context_enabled=self.group_context_enabled,
            doc_context_enabled=self.doc_context_enabled,
            access_role=self.access_role,
            cohorts=list(self.cohorts),
            effective_date=self.effective_date,
            expires_on=self.expires_on,
        )
        return payload
