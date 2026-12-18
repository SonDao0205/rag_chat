"""Cổng nối với parser và chỉ mục của W1 (P2-E.2).

Hàng chờ chỉ phụ thuộc hai Protocol dưới đây. Adapter thật nằm ở
app/documents/backends.py. Test dùng bản giả xác định trong
tests/documents/fakes.py, không tải model.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from psycopg_pool import ConnectionPool


class ParseError(Exception):
    """Tệp không trích xuất được. code và message đi thẳng vào tác vụ failed."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class IndexingError(Exception):
    """Một trong hai chỉ mục (Dense, BM25) chưa sẵn sàng. Bản chưa được công bố."""


@dataclass(frozen=True)
class ParsedChunk:
    """Đoạn do parser tạo, chưa có định danh. Định danh gán ở service."""

    text: str
    page: int | None = None
    section: str | None = None
    paragraph: int | None = None
    token_count: int = 0
    table: dict[str, Any] | None = None


@dataclass(frozen=True)
class IndexableChunk:
    """Đoạn đã có chunk_id ổn định, đưa vào Dense và BM25."""

    chunk_id: str
    chunk_index: int
    text: str


class DocumentParser(Protocol):
    def parse(self, path: Path, doc_format: str) -> Sequence[ParsedChunk]:
        """Trích văn bản và chia đoạn. Ném ParseError khi tệp hỏng hoặc không có chữ."""
        ...


class DocumentIndexer(Protocol):
    def index_version(self, version_id: str, chunks: Sequence[IndexableChunk]) -> None:
        """Ghi vector Dense theo chunk_id và chuẩn bị BM25; chạy lại không trùng.

        Chỉ trả về khi cả hai chỉ mục sẵn sàng. Ném IndexingError nếu không.
        """
        ...

    def discard_version(self, version_id: str) -> None:
        """Gỡ phần đã ghi dở của một phiên bản chưa công bố."""
        ...

    def remove_versions(self, version_ids: Sequence[str]) -> None:
        """Xóa vector của các phiên bản đã xóa rồi dựng lại BM25."""
        ...

    def restore(self, pool: ConnectionPool) -> None:
        """Dựng lại phần chỉ mục nằm trong bộ nhớ (BM25) từ PostgreSQL khi khởi động."""
        ...
