"""Giới hạn tần suất và quota ngày cho POST /chat (P3-G.2).

Tần suất đếm trong bộ nhớ một tiến trình theo IP và theo user_id, cùng cơ chế
cửa sổ trượt của đăng nhập. Quota ngày đếm theo tài khoản trong bảng
chat_daily_usage, ngày tính theo giờ Việt Nam. Cả hai chạy trước mọi lời gọi mô hình.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import datetime, timedelta

from app.auth.rate_limit import LoginRateLimiter
from app.core.db import DbConnection
from app.core.errors import ApiError
from app.stats.vietnam_day import VIETNAM_TZ, vietnam_today

WINDOW_SECONDS = 60.0
RATE_LIMITED_MESSAGE = "Bạn gửi câu hỏi quá nhanh. Vui lòng thử lại sau."
QUOTA_MESSAGE = "Bạn đã dùng hết số câu hỏi trong ngày. Vui lòng thử lại vào ngày mai."


class ChatRateLimiter:
    """Cửa sổ trượt riêng cho IP và cho tài khoản."""

    def __init__(self, *, per_minute: int, clock: Callable[[], float] = time.monotonic) -> None:
        self._by_ip = LoginRateLimiter(
            max_attempts=per_minute, window_seconds=WINDOW_SECONDS, clock=clock
        )
        self._by_user = LoginRateLimiter(
            max_attempts=per_minute, window_seconds=WINDOW_SECONDS, clock=clock
        )

    def enforce(self, *, client_host: str, user_id: str) -> None:
        for limiter, key in ((self._by_ip, client_host), (self._by_user, user_id)):
            retry_after = limiter.register_attempt(key)
            if retry_after is not None:
                raise ApiError(
                    429,
                    "rate_limited",
                    RATE_LIMITED_MESSAGE,
                    headers={"Retry-After": str(retry_after)},
                )


def seconds_until_next_vietnam_day(now: datetime | None = None) -> int:
    moment = (now if now is not None else datetime.now(VIETNAM_TZ)).astimezone(VIETNAM_TZ)
    tomorrow = datetime.combine(moment.date() + timedelta(days=1), datetime.min.time(), VIETNAM_TZ)
    return max(1, int((tomorrow - moment).total_seconds()) + 1)


def consume_daily_quota(connection: DbConnection, *, user_id: str, limit: int) -> None:
    """Tăng bộ đếm ngày nguyên tử, ném 429 khi đã đạt limit.

    Lượt vượt không làm tăng bộ đếm. Mỗi lượt được nhận tính một đơn vị, kể cả khi sau đó
    gặp lỗi dịch vụ.
    """
    row = connection.execute(
        """
        INSERT INTO chat_daily_usage (user_id, usage_date, request_count)
        VALUES (%s, %s, 1)
        ON CONFLICT (user_id, usage_date)
        DO UPDATE SET request_count = chat_daily_usage.request_count + 1
        WHERE chat_daily_usage.request_count < %s
        RETURNING request_count
        """,
        (user_id, vietnam_today(), limit),
    ).fetchone()
    if row is None:
        raise ApiError(
            429,
            "rate_limited",
            QUOTA_MESSAGE,
            headers={"Retry-After": str(seconds_until_next_vietnam_day())},
        )
