"""Số liệu tài liệu cho GET /admin/stats.

Phase 01 chưa có module documents nên khối documents trả toàn số 0, đúng
phản hồi success_before_collectors_registered của hợp đồng admin.stats.
P2-E.4 sẽ cung cấp bộ đọc thật qua DocumentStatsProvider.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from app.core.db import DbConnection


@dataclass(frozen=True)
class DocumentCounts:
    total: int = 0
    by_format: dict[str, int] = field(default_factory=dict)
    chunks: int = 0
    indexed: int = 0
    indexed_ratio: float = 0.0
    context_documents: int = 0
    context_groups: int = 0

    def as_payload(self) -> dict[str, object]:
        return {
            "total": self.total,
            "by_format": dict(self.by_format),
            "chunks": self.chunks,
            "indexed": self.indexed,
            "indexed_ratio": self.indexed_ratio,
            "context_documents": self.context_documents,
            "context_groups": self.context_groups,
        }


class DocumentStatsProvider(Protocol):
    """Đọc số liệu tài liệu từ module P2-E."""

    def read_counts(self, connection: DbConnection) -> DocumentCounts: ...


class EmptyDocumentStatsProvider:
    """Mặc định của Phase 01 khi module tài liệu chưa tồn tại."""

    def read_counts(self, connection: DbConnection) -> DocumentCounts:
        del connection
        return DocumentCounts(by_format={"pdf": 0, "docx": 0, "txt": 0})
