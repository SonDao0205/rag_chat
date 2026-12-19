"""Cross-Encoder xếp hạng lại: Protocol, bản giả tất định và bản sentence-transformers."""

from __future__ import annotations

import math
import threading
from collections.abc import Sequence
from typing import Any, Protocol

from app.indexing import tokenize


class Reranker(Protocol):
    """Chấm điểm mức liên quan của từng đoạn với câu hỏi, trong khoảng [0, 1]."""

    def score(self, query: str, texts: Sequence[str]) -> list[float]: ...


class LexicalFakeReranker:
    """Bản giả tất định cho test: tỉ lệ token câu hỏi xuất hiện trong đoạn.

    Không dùng mô hình, không mạng. Điểm 0 khi hai bên không chung token nào.
    """

    def score(self, query: str, texts: Sequence[str]) -> list[float]:
        wanted = set(tokenize(query))
        if not wanted:
            return [0.0 for _ in texts]
        return [len(wanted & set(tokenize(text))) / len(wanted) for text in texts]


class CrossEncoderReranker:
    """Cross-Encoder của sentence-transformers, nạp lười ở lần chấm đầu.

    Điểm thô (logit) được đưa qua sigmoid để ra [0, 1] ổn định giữa các phiên bản
    thư viện. Cần mô hình đã có sẵn trên máy khi chạy thật; test không dùng lớp này.
    """

    def __init__(self, model_name: str, *, batch_size: int = 16) -> None:
        self._model_name = model_name
        self._batch_size = batch_size
        self._model: Any | None = None
        self._lock = threading.Lock()

    def _load(self) -> Any:
        with self._lock:
            if self._model is None:
                from sentence_transformers import CrossEncoder

                self._model = CrossEncoder(self._model_name)
            return self._model

    def score(self, query: str, texts: Sequence[str]) -> list[float]:
        if not texts:
            return []
        model = self._model if self._model is not None else self._load()
        pairs = [(query, text) for text in texts]
        raw = model.predict(pairs, batch_size=self._batch_size, activation_fn=_identity)
        return [_sigmoid(float(value)) for value in raw]


def _identity(value: Any) -> Any:
    return value


def _sigmoid(value: float) -> float:
    if value >= 0:
        return 1.0 / (1.0 + math.exp(-value))
    exp = math.exp(value)
    return exp / (1.0 + exp)
