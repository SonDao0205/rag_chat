"""Cổng gọi mô hình do Generator và Validator dùng (Protocol, không nhập mã của W1).

Điều phối nối `ModelClient` của W1 vào `ModelPort` và ánh xạ lỗi của W1 sang
`ModelCallError`. Test dùng bản giả; không có mạng trong test.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol


class ModelCallError(Exception):
    """Gọi mô hình thất bại: hết thời gian, lỗi mạng, phản hồi không dùng được."""


class ModelReply(Protocol):
    @property
    def content(self) -> str: ...


class ModelPort(Protocol):
    """Gọi một vai mô hình (`generator`, `validator`, ...) với danh sách thông điệp."""

    async def complete(
        self,
        role: str,
        messages: Sequence[Mapping[str, str]],
        *,
        response_format: Mapping[str, str] | None = None,
        deadline: float | None = None,
    ) -> ModelReply: ...
