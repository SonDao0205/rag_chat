"""Deadline tổng của một lượt hỏi, truyền xuống từng bước (P3-G.2)."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable

from app.core.errors import ApiError

DEADLINE_MESSAGE = "Hết thời gian xử lý câu hỏi. Vui lòng thử lại."


class Deadline:
    """Mốc hết hạn tính từ lúc tạo. clock thay được trong test."""

    def __init__(self, seconds: float, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._expires_at = clock() + seconds

    def remaining(self) -> float:
        """Số giây còn lại, không âm."""
        return max(0.0, self._expires_at - self._clock())

    async def run[T](self, factory: Callable[[], Awaitable[T]]) -> T:
        """Chạy một bước, ném 504 deadline_exceeded khi quá hạn.

        Nhận factory để không tạo coroutine khi đã hết hạn.
        """
        if self.remaining() <= 0:
            raise ApiError(504, "deadline_exceeded", DEADLINE_MESSAGE)
        try:
            async with asyncio.timeout(self.remaining()):
                return await factory()
        except TimeoutError as exc:
            raise ApiError(504, "deadline_exceeded", DEADLINE_MESSAGE) from exc
