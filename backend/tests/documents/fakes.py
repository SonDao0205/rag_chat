"""Parser và chỉ mục giả xác định cho test tài liệu, không tải model."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from psycopg_pool import ConnectionPool

from app.documents.ingestion.ports import (
    IndexableChunk,
    IndexingError,
    ParsedChunk,
    ParseError,
)


class FakeParser:
    """Mỗi đoạn cách nhau dòng trống là một chunk. Chuỗi CORRUPT làm tệp hỏng."""

    def parse(self, path: Path, doc_format: str) -> Sequence[ParsedChunk]:
        text = path.read_text(encoding="utf-8", errors="replace")
        if "CORRUPT" in text:
            raise ParseError("parse_failed", "Không trích xuất được văn bản.")
        parts = [part.strip() for part in text.split("\n\n") if part.strip()]
        return [
            ParsedChunk(
                text=part, page=index + 1, paragraph=index + 1, token_count=len(part.split())
            )
            for index, part in enumerate(parts)
        ]


class FakeIndexer:
    def __init__(self) -> None:
        self.vectors: dict[str, dict[str, str]] = {}
        self.fail = False
        self.bm25_rebuilds = 0

    def index_version(self, version_id: str, chunks: Sequence[IndexableChunk]) -> None:
        if self.fail:
            raise IndexingError("fake index lỗi")
        self.vectors[version_id] = {chunk.chunk_id: chunk.text for chunk in chunks}

    def discard_version(self, version_id: str) -> None:
        self.vectors.pop(version_id, None)

    def remove_versions(self, version_ids: Sequence[str]) -> None:
        for version_id in version_ids:
            self.vectors.pop(version_id, None)
        self.bm25_rebuilds += 1

    def restore(self, pool: ConnectionPool) -> None:
        return None
