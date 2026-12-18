"""Parser và chia chunk (P2-B). Điểm vào: `parse_and_chunk`."""

from __future__ import annotations

from pathlib import Path

from app.documents.parsing.chunker import ChunkConfig, chunk_document
from app.documents.parsing.errors import ParseError
from app.documents.parsing.extract import extract_document
from app.documents.parsing.models import (
    Chunk,
    ChunkMeta,
    ExtractedDocument,
    Location,
    chunk_id_for,
    version_id_for,
)
from app.documents.parsing.pii import looks_like_personal_list
from app.documents.parsing.validation import MAX_UPLOAD_BYTES, validate_file


def parse_and_chunk(
    path: Path,
    filename: str,
    meta: ChunkMeta,
    media_type: str | None = None,
    config: ChunkConfig | None = None,
) -> list[Chunk]:
    """Kiểm tra, trích xuất và chia chunk một tệp.

    Ném ParseError khi tệp không đạt (xem `ParseError.code`). Cùng nội dung và
    metadata luôn cho cùng `version_id` và `chunk_id`.
    """
    return chunk_document(extract_document(path, filename, media_type), meta, config)


__all__ = [
    "MAX_UPLOAD_BYTES",
    "Chunk",
    "ChunkConfig",
    "ChunkMeta",
    "ExtractedDocument",
    "Location",
    "ParseError",
    "chunk_document",
    "chunk_id_for",
    "extract_document",
    "looks_like_personal_list",
    "parse_and_chunk",
    "validate_file",
    "version_id_for",
]
