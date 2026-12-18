"""Chỉ mục Dense trên ChromaDB Persistent (P2-C.1).

Mỗi chunk là một vector với id là `chunk_id` và metadata `version_id`. Độ đo cosine.
Tìm kiếm lọc theo `version_id` bằng `$in`. Ghi lại cùng `chunk_id` là ghi đè
(idempotent), nên chạy lại tác vụ không tạo trùng.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal

import chromadb
from chromadb.api.types import Where
from chromadb.config import Settings

from app.indexing.embedder import Embedder
from app.indexing.types import IndexChunk

DEFAULT_COLLECTION: Final[str] = "chunks"
_EMBED_BATCH: Final[int] = 64
_FINGERPRINT_KEY: Final[str] = "embedder"


def _in_versions(version_ids: list[str]) -> Where:
    values: list[str | int | float | bool] = list(version_ids)
    condition: dict[Literal["$in", "$nin"], list[str | int | float | bool]] = {"$in": values}
    return {"version_id": condition}


class EmbeddingMismatchError(RuntimeError):
    """Chỉ mục đã dựng bằng mô hình embedding khác; phải dựng lại trước khi dùng."""


@dataclass(frozen=True)
class DenseHit:
    chunk_id: str
    version_id: str
    score: float  # độ tương đồng cosine, càng cao càng gần (1 - khoảng cách)


class DenseIndex:
    """ChromaDB collection kèm Embedder cố định."""

    def __init__(
        self,
        path: Path,
        embedder: Embedder,
        collection_name: str = DEFAULT_COLLECTION,
    ) -> None:
        path.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=str(path), settings=Settings(anonymized_telemetry=False)
        )
        self._embedder = embedder
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine", _FINGERPRINT_KEY: embedder.name},
            embedding_function=None,
        )
        stored = (self._collection.metadata or {}).get(_FINGERPRINT_KEY)
        if stored != embedder.name:
            raise EmbeddingMismatchError(
                f"Chỉ mục dựng bằng {stored!r}, đang dùng {embedder.name!r}. Dựng lại chỉ mục."
            )

    def upsert(self, chunks: Iterable[IndexChunk]) -> int:
        """Embedding và ghi chunk theo `chunk_id` kèm metadata `version_id`. Trả số chunk đã ghi."""
        items = list(chunks)
        for start in range(0, len(items), _EMBED_BATCH):
            batch = items[start : start + _EMBED_BATCH]
            vectors = self._embedder.embed([chunk.text for chunk in batch])
            self._collection.upsert(
                ids=[chunk.chunk_id for chunk in batch],
                embeddings=vectors,  # type: ignore[arg-type]
                metadatas=[{"version_id": chunk.version_id} for chunk in batch],
            )
        return len(items)

    def search(self, query: str, version_ids: Sequence[str], top_k: int = 10) -> list[DenseHit]:
        """Tìm chunk gần nhất với `query` trong các phiên bản `version_ids`.

        Tập rỗng thì trả rỗng, không truy vấn ChromaDB. Kết quả giảm dần theo `score`.
        """
        ids = list(dict.fromkeys(version_ids))
        if not ids or top_k <= 0:
            return []
        available = self._collection.count()
        if available == 0:
            return []
        result = self._collection.query(
            query_embeddings=self._embedder.embed([query]),  # type: ignore[arg-type]
            n_results=min(top_k, available),
            where=_in_versions(ids),
            include=["metadatas", "distances"],
        )
        found_ids = (result["ids"] or [[]])[0]
        metadatas = (result["metadatas"] or [[]])[0]
        distances = (result["distances"] or [[]])[0]
        return [
            DenseHit(chunk_id, str((meta or {})["version_id"]), 1.0 - float(distance))
            for chunk_id, meta, distance in zip(found_ids, metadatas, distances, strict=True)
        ]

    def delete_versions(self, version_ids: Sequence[str]) -> None:
        """Xóa mọi vector thuộc các phiên bản đã cho. Chạy lại nhiều lần vẫn an toàn."""
        ids = list(dict.fromkeys(version_ids))
        if ids:
            self._collection.delete(where=_in_versions(ids))

    def count(self, version_ids: Sequence[str] | None = None) -> int:
        """Số vector trong toàn chỉ mục, hoặc trong các phiên bản đã cho."""
        if version_ids is None:
            return int(self._collection.count())
        ids = list(dict.fromkeys(version_ids))
        if not ids:
            return 0
        got = self._collection.get(where=_in_versions(ids), include=[])
        return len(got["ids"])

    def chunk_ids(self, version_id: str) -> set[str]:
        """Các `chunk_id` đang lưu của một phiên bản, để đối chiếu với PostgreSQL."""
        got = self._collection.get(where={"version_id": version_id}, include=[])
        return set(got["ids"])
