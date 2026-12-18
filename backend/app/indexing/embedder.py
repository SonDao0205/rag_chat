"""Interface embedding và hai cài đặt: giả lập xác định cho test, bge-m3 cho chạy thật."""

from __future__ import annotations

import hashlib
import math
from collections.abc import Sequence
from typing import Protocol

from app.indexing.tokenizer import tokenize


class Embedder(Protocol):
    """Tạo vector cho văn bản; tài liệu và truy vấn của một chỉ mục dùng chung một Embedder."""

    @property
    def name(self) -> str:
        """Định danh mô hình và cấu hình ảnh hưởng vector; đổi thì phải dựng lại chỉ mục."""
        ...

    @property
    def dimension(self) -> int: ...

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Vector đã chuẩn hóa độ dài, thứ tự khớp `texts`."""
        ...


class HashingEmbedder:
    """Embedding giả lập xác định: băm token vào vector cố định rồi chuẩn hóa L2.

    Không cần tải mô hình. Văn bản chung token thì gần nhau theo cosine, đủ để
    kiểm thử xếp hạng và lọc.
    """

    def __init__(self, dimension: int = 256) -> None:
        if dimension <= 0:
            raise ValueError("dimension phải dương")
        self._dimension = dimension

    @property
    def name(self) -> str:
        return f"hashing-{self._dimension}"

    @property
    def dimension(self) -> int:
        return self._dimension

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]

    def _embed_one(self, text: str) -> list[float]:
        vector = [0.0] * self._dimension
        for token in tokenize(text):
            digest = hashlib.blake2b(token.encode(), digest_size=8).digest()
            slot = int.from_bytes(digest[:4], "big") % self._dimension
            vector[slot] += 1.0 if digest[4] & 1 else -1.0
        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0.0:
            vector[0] = 1.0
            return vector
        return [value / norm for value in vector]


class SentenceTransformerEmbedder:
    """BAAI/bge-m3 qua sentence-transformers. Chỉ nạp mô hình ở lần `embed` đầu.

    Không dùng trong test. Tên mô hình lấy từ cấu hình của người gọi.
    """

    def __init__(self, model_name: str = "BAAI/bge-m3", batch_size: int = 16) -> None:
        self._model_name = model_name
        self._batch_size = batch_size
        self._model: object | None = None
        self._dimension: int | None = None

    @property
    def name(self) -> str:
        return f"sentence-transformers:{self._model_name}"

    @property
    def dimension(self) -> int:
        if self._dimension is None:
            self._load()
        assert self._dimension is not None
        return self._dimension

    def _load(self) -> object:
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(self._model_name)
            self._model = model
            self._dimension = int(model.get_sentence_embedding_dimension() or 0)
        return self._model

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        model = self._load()
        vectors = model.encode(  # type: ignore[attr-defined]
            list(texts),
            batch_size=self._batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        return [[float(x) for x in row] for row in vectors]
