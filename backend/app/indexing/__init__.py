"""Hai chỉ mục truy xuất (P2-C): Dense (ChromaDB) và BM25 trong bộ nhớ.

Cả hai khóa theo `chunk_id` và lọc theo tập `version_id`. P2-E dùng
`DenseIndex.upsert/delete_versions` và `Bm25Index.prepare/publish`; P3-C dùng
`DenseIndex.search` và `Bm25Index.search`.
"""

from __future__ import annotations

from app.indexing.bm25 import Bm25Hit, Bm25Index, Bm25Snapshot
from app.indexing.dense import DenseHit, DenseIndex, EmbeddingMismatchError
from app.indexing.embedder import Embedder, HashingEmbedder, SentenceTransformerEmbedder
from app.indexing.tokenizer import tokenize
from app.indexing.types import IndexChunk

__all__ = [
    "Bm25Hit",
    "Bm25Index",
    "Bm25Snapshot",
    "DenseHit",
    "DenseIndex",
    "Embedder",
    "EmbeddingMismatchError",
    "HashingEmbedder",
    "IndexChunk",
    "SentenceTransformerEmbedder",
    "tokenize",
]
