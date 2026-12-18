"""Nối parser và chỉ mục của P2-B, P2-C vào cổng của hàng chờ nạp (P2-E).

ParsingAdapter bọc `app.documents.parsing`, IndexingAdapter bọc DenseIndex và
Bm25Index. Chunk và chunk_id lưu trong PostgreSQL do hàng chờ gán; parser chỉ
cung cấp văn bản và vị trí, nên metadata cấp tài liệu để giá trị trung tính.
Metadata thật được ghép từ PostgreSQL khi đọc chunk (catalog.public.read_chunks).
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from psycopg_pool import ConnectionPool

from app.core.config import Settings
from app.documents.catalog.repository import CatalogRepository
from app.documents.ingestion.ports import (
    IndexableChunk,
    IndexingError,
    ParsedChunk,
)
from app.documents.ingestion.ports import ParseError as IngestionParseError
from app.documents.parsing import (
    ChunkMeta,
    chunk_document,
    extract_document,
    looks_like_personal_list,
)
from app.documents.parsing import ParseError as ParserParseError
from app.indexing import Bm25Index, DenseIndex, Embedder, SentenceTransformerEmbedder

logger = logging.getLogger(__name__)

EMBEDDING_MODEL = "BAAI/bge-m3"
PERSONAL_LIST = (
    "personal_data_detected",
    "Tệp chứa danh sách định danh cá nhân. Che hoặc loại dữ liệu cá nhân rồi nạp lại.",
)
_NEUTRAL_META = ChunkMeta(
    doc_id="-", version="-", group_id="-", access_role="student", effective_date="1970-01-01"
)


class ParsingAdapter:
    """DocumentParser thật: kiểm tra, trích xuất, chia chunk, từ chối danh sách cá nhân."""

    def parse(self, path: Path, doc_format: str) -> Sequence[ParsedChunk]:
        try:
            document = extract_document(path, f"tai-lieu.{doc_format}")
            chunks = chunk_document(document, _NEUTRAL_META)
        except ParserParseError as error:
            raise IngestionParseError(error.code, error.message) from error
        if looks_like_personal_list("\n".join(chunk.text for chunk in chunks)):
            raise IngestionParseError(*PERSONAL_LIST)
        return [
            ParsedChunk(
                text=chunk.text,
                page=chunk.location.page,
                section=chunk.location.section,
                paragraph=chunk.location.paragraph,
                token_count=chunk.token_count,
                table=chunk.table,
            )
            for chunk in chunks
        ]


@dataclass(frozen=True)
class _IndexItem:
    chunk_id: str
    version_id: str
    text: str


class IndexingAdapter:
    """DocumentIndexer thật trên ChromaDB và BM25 trong bộ nhớ.

    Bản chưa công bố có thể nằm trong chỉ mục: truy xuất luôn lọc theo tập
    version_id đủ điều kiện lấy từ PostgreSQL nên nó không được trả ra. Ghi
    BM25 qua khóa riêng vì luồng nạp và yêu cầu xóa cùng đổi snapshot.
    """

    def __init__(self, dense: DenseIndex, bm25: Bm25Index) -> None:
        self.dense = dense
        self.bm25 = bm25
        self._bm25_lock = threading.Lock()

    def index_version(self, version_id: str, chunks: Sequence[IndexableChunk]) -> None:
        items = [_IndexItem(c.chunk_id, version_id, c.text) for c in chunks]
        try:
            self.dense.upsert(items)
            self._swap_bm25(add=items, remove=[version_id])
        except Exception as error:
            raise IndexingError("Không ghi được chỉ mục Dense hoặc BM25.") from error

    def discard_version(self, version_id: str) -> None:
        self.remove_versions([version_id])

    def remove_versions(self, version_ids: Sequence[str]) -> None:
        if not version_ids:
            return
        try:
            self.dense.delete_versions(version_ids)
            self._swap_bm25(add=[], remove=version_ids)
        except Exception as error:
            raise IndexingError("Không gỡ được phiên bản khỏi chỉ mục.") from error

    def restore(self, pool: ConnectionPool) -> None:
        """Dựng lại BM25 từ chunk của các bản đã công bố trong PostgreSQL."""
        with pool.connection() as connection:
            repository = CatalogRepository(connection)
            version_ids = [v.version_id for v in repository.list_published_versions()]
            chunks = repository.read_chunks(version_ids) if version_ids else []
        with self._bm25_lock:
            self.bm25.rebuild(lambda: chunks)
        logger.info("Dựng lại BM25: %d chunk của %d phiên bản", len(chunks), len(version_ids))

    def _swap_bm25(self, *, add: Sequence[_IndexItem], remove: Sequence[str]) -> None:
        with self._bm25_lock:
            self.bm25.publish(self.bm25.derive(add=add, remove_versions=remove))


@dataclass(frozen=True)
class DocumentBackends:
    parser: ParsingAdapter
    indexer: IndexingAdapter


def build_backends(settings: Settings, embedder: Embedder | None = None) -> DocumentBackends:
    """Backends cho môi trường chạy thật: bge-m3 nạp lười ở lần embed đầu."""
    chosen = embedder if embedder is not None else SentenceTransformerEmbedder(EMBEDDING_MODEL)
    dense = DenseIndex(settings.chroma_path, chosen)
    return DocumentBackends(ParsingAdapter(), IndexingAdapter(dense, Bm25Index()))
