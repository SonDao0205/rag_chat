"""Chỉ mục BM25 trong bộ nhớ với snapshot bất biến và hoán đổi nguyên tử (P2-C.2, P2-C.3).

Quy trình công bố cho P2-E:
    1. `snapshot = index.prepare(chunks)` (hoặc `index.derive(...)`) trước khi công bố.
    2. Cập nhật PostgreSQL trong giao dịch.
    3. `index.publish(snapshot)` sau khi commit. Người đọc đang chạy giữ snapshot cũ
       đến hết lượt tìm, người đọc mới thấy snapshot mới. Không có trạng thái nửa vời.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Collection, Iterable, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from rank_bm25 import BM25Okapi  # type: ignore[import-untyped]

from app.indexing.tokenizer import tokenize
from app.indexing.types import IndexChunk


@dataclass(frozen=True)
class Bm25Hit:
    chunk_id: str
    version_id: str
    score: float


class Bm25Snapshot:
    """Bản chỉ mục bất biến sau khi dựng: nhiều luồng đọc đồng thời an toàn."""

    def __init__(
        self,
        chunk_ids: Sequence[str],
        version_ids: Sequence[str],
        tokens: Sequence[Sequence[str]],
        generation: int = 0,
    ) -> None:
        if not len(chunk_ids) == len(version_ids) == len(tokens):
            raise ValueError("chunk_ids, version_ids và tokens phải cùng độ dài")
        self._chunk_ids = tuple(chunk_ids)
        self._version_ids = tuple(version_ids)
        self._tokens = tuple(tuple(t) for t in tokens)
        self._vocab = tuple(frozenset(t) for t in self._tokens)
        self.generation = generation
        self._by_version: dict[str, list[int]] = {}
        for position, version_id in enumerate(self._version_ids):
            self._by_version.setdefault(version_id, []).append(position)
        self._bm25: Any = BM25Okapi([list(t) or [""] for t in self._tokens]) if tokens else None

    def __len__(self) -> int:
        return len(self._chunk_ids)

    @property
    def version_ids(self) -> frozenset[str]:
        return frozenset(self._by_version)

    def chunk_ids_of(self, version_id: str) -> list[str]:
        return [self._chunk_ids[i] for i in self._by_version.get(version_id, [])]

    def search(self, query: str, version_ids: Collection[str], top_k: int = 10) -> list[Bm25Hit]:
        """Xếp hạng chỉ các chunk thuộc `version_ids`. Bỏ chunk không chứa token truy vấn."""
        if self._bm25 is None or top_k <= 0:
            return []
        positions = sorted(
            position for vid in set(version_ids) for position in self._by_version.get(vid, [])
        )
        query_tokens = tokenize(query)
        if not positions or not query_tokens:
            return []
        scores = np.asarray(self._bm25.get_batch_scores(query_tokens, positions), dtype=float)
        wanted = set(query_tokens)
        order = sorted(
            (i for i in range(len(positions)) if self._vocab[positions[i]] & wanted),
            key=lambda i: (-scores[i], positions[i]),
        )
        return [
            Bm25Hit(
                self._chunk_ids[positions[i]],
                self._version_ids[positions[i]],
                float(scores[i]),
            )
            for i in order[:top_k]
        ]

    def derive(
        self,
        add: Iterable[IndexChunk] = (),
        remove_versions: Collection[str] = (),
        generation: int | None = None,
    ) -> Bm25Snapshot:
        """Snapshot mới: bỏ các phiên bản `remove_versions`, thêm `add`. Snapshot này không đổi.

        Chunk trong `add` thay thế chunk cùng `chunk_id` đang có. Dùng khi công bố hoặc xóa
        tài liệu mà không phải đọc lại toàn bộ PostgreSQL.
        """
        drop = set(remove_versions)
        added = {chunk.chunk_id: chunk for chunk in add}
        chunk_ids: list[str] = []
        version_ids: list[str] = []
        tokens: list[Sequence[str]] = []
        for cid, vid, toks in zip(self._chunk_ids, self._version_ids, self._tokens, strict=True):
            if vid in drop or cid in added:
                continue
            chunk_ids.append(cid)
            version_ids.append(vid)
            tokens.append(toks)
        for chunk in added.values():
            chunk_ids.append(chunk.chunk_id)
            version_ids.append(chunk.version_id)
            tokens.append(tokenize(chunk.text))
        return Bm25Snapshot(
            chunk_ids,
            version_ids,
            tokens,
            self.generation + 1 if generation is None else generation,
        )


class Bm25Index:
    """Giữ snapshot hiện hành. Đọc không khóa, ghi (`publish`) hoán đổi một tham chiếu."""

    def __init__(self, snapshot: Bm25Snapshot | None = None) -> None:
        self._current = snapshot or Bm25Snapshot((), (), ())
        self._write_lock = threading.Lock()

    def current(self) -> Bm25Snapshot:
        """Snapshot hiện hành. Giữ tham chiếu này trong suốt một lượt truy xuất để đọc nhất quán."""
        return self._current

    def search(self, query: str, version_ids: Collection[str], top_k: int = 10) -> list[Bm25Hit]:
        """Tìm trên snapshot hiện hành (một lần đọc tham chiếu)."""
        return self._current.search(query, version_ids, top_k)

    def prepare(self, chunks: Iterable[IndexChunk]) -> Bm25Snapshot:
        """Dựng snapshot mới từ toàn bộ chunk (khi khởi động hoặc dựng lại). Chưa công bố."""
        items = list(chunks)
        return Bm25Snapshot(
            [c.chunk_id for c in items],
            [c.version_id for c in items],
            [tokenize(c.text) for c in items],
            self._current.generation + 1,
        )

    def derive(
        self, add: Iterable[IndexChunk] = (), remove_versions: Collection[str] = ()
    ) -> Bm25Snapshot:
        """Snapshot mới dựa trên snapshot hiện hành (thêm/bỏ phiên bản). Chưa công bố."""
        return self._current.derive(add, remove_versions, self._current.generation + 1)

    def publish(self, snapshot: Bm25Snapshot) -> Bm25Snapshot:
        """Hoán đổi nguyên tử sang `snapshot`, trả snapshot cũ."""
        with self._write_lock:
            previous, self._current = self._current, snapshot
        return previous

    def rebuild(self, load_chunks: Callable[[], Iterable[IndexChunk]]) -> Bm25Snapshot:
        """Dựng từ nguồn (PostgreSQL) và công bố ngay. Dùng khi khởi động."""
        snapshot = self.prepare(load_chunks())
        self.publish(snapshot)
        return snapshot
