"""Truy xuất lai (P3-C): Dense + BM25 cùng tập phiên bản đủ điều kiện, RRF, Cross-Encoder.

Điểm vào: `Retriever.retrieve` hoặc hàm `retrieve`. Kết quả theo hợp đồng
chat.internal.retrieval_result (`RetrievalResult.as_payload`).
"""

from __future__ import annotations

from app.retrieval.fusion import reciprocal_rank_fusion
from app.retrieval.rerank import CrossEncoderReranker, LexicalFakeReranker, Reranker
from app.retrieval.service import Retriever, retrieve
from app.retrieval.types import Candidate, RetrievalResult, Scores, make_excerpt

__all__ = [
    "Candidate",
    "CrossEncoderReranker",
    "LexicalFakeReranker",
    "RetrievalResult",
    "Reranker",
    "Retriever",
    "Scores",
    "make_excerpt",
    "reciprocal_rank_fusion",
    "retrieve",
]
