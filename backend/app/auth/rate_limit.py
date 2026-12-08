"""Giới hạn tần suất đăng nhập theo email chuẩn hóa và IP.

Bộ đếm nằm trong bộ nhớ một tiến trình và reset khi khởi động lại, đúng
docs/SECURITY.md mục 1. Chỉ dùng request.client.host do máy chủ thấy, bỏ
qua X-Forwarded-For và X-Real-IP do client tự khai. Bộ đếm tính cả email
chưa tồn tại vì khóa là cặp email chuẩn hóa với IP.
"""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from collections.abc import Callable
from typing import Final

from fastapi import Request

from app.auth.identifiers import normalize_email
from app.core.errors import ApiError

DEFAULT_MAX_ATTEMPTS: Final = 5
DEFAULT_WINDOW_SECONDS: Final = 60.0


def request_client_host(request: Request) -> str:
    """Trả IP kết nối do máy chủ thấy, bỏ qua header do client gửi."""
    client = request.client
    return client.host if client is not None else "unknown"


def login_rate_limit_key(email: str, client_host: str) -> str:
    """Khóa đếm gồm email chuẩn hóa và IP."""
    return f"{normalize_email(email)}|{client_host}"


class LoginRateLimiter:
    """Cửa sổ trượt đếm số lần thử đăng nhập trong bộ nhớ."""

    def __init__(
        self,
        *,
        max_attempts: int = DEFAULT_MAX_ATTEMPTS,
        window_seconds: float = DEFAULT_WINDOW_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if max_attempts <= 0:
            raise ValueError("max_attempts phải lớn hơn 0")
        if window_seconds <= 0:
            raise ValueError("window_seconds phải lớn hơn 0")
        self._max_attempts = max_attempts
        self._window_seconds = window_seconds
        self._clock = clock
        self._attempts: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def register_attempt(self, key: str) -> int | None:
        """Ghi một lần thử. Trả số giây phải chờ khi đã vượt ngưỡng."""
        now = self._clock()
        with self._lock:
            attempts = self._attempts.setdefault(key, deque())
            cutoff = now - self._window_seconds
            while attempts and attempts[0] <= cutoff:
                attempts.popleft()
            if len(attempts) >= self._max_attempts:
                retry_after = attempts[0] + self._window_seconds - now
                return max(1, math.ceil(retry_after))
            attempts.append(now)
            return None

    def reset(self, key: str) -> None:
        """Xóa bộ đếm sau khi đăng nhập thành công."""
        with self._lock:
            self._attempts.pop(key, None)

    def clear(self) -> None:
        """Xóa toàn bộ bộ đếm, dùng cho kiểm thử."""
        with self._lock:
            self._attempts.clear()


def enforce_login_rate_limit(limiter: LoginRateLimiter, request: Request, email: str) -> None:
    """Ghi một lần thử đăng nhập, ném 429 kèm Retry-After khi vượt ngưỡng."""
    key = login_rate_limit_key(email, request_client_host(request))
    retry_after = limiter.register_attempt(key)
    if retry_after is not None:
        raise ApiError(
            429,
            "rate_limited",
            "Quá nhiều lần thử đăng nhập. Vui lòng thử lại sau.",
            headers={"Retry-After": str(retry_after)},
        )
