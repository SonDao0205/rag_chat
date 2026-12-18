"""Hình dạng tối thiểu của chunk mà hai chỉ mục cần."""

from __future__ import annotations

from typing import Protocol


class IndexChunk(Protocol):
    """Chunk đưa vào chỉ mục. `documents.parsing.Chunk` và bản ghi chunk của PostgreSQL đều thỏa."""

    @property
    def chunk_id(self) -> str: ...

    @property
    def version_id(self) -> str: ...

    @property
    def text(self) -> str: ...
