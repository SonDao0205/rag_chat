"""Ngày Việt Nam dùng cho bộ đếm thống kê.

Mọi mốc ngày trong bảng admin_stats_daily tính theo Asia/Ho_Chi_Minh,
không theo UTC. Khung mặc định là 7 ngày gồm hôm nay, đúng hợp đồng
admin.stats và quyết định G7.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Final
from zoneinfo import ZoneInfo

VIETNAM_TZ: Final = ZoneInfo("Asia/Ho_Chi_Minh")
DAILY_WINDOW_DAYS: Final = 7


def vietnam_today(now: datetime | None = None) -> date:
    """Ngày hiện tại theo múi giờ Việt Nam."""
    moment = now if now is not None else datetime.now(VIETNAM_TZ)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=VIETNAM_TZ)
    return moment.astimezone(VIETNAM_TZ).date()


def daily_window(today: date, days: int = DAILY_WINDOW_DAYS) -> list[date]:
    """Danh sách ngày liên tiếp kết thúc ở today, cũ đến mới."""
    if days <= 0:
        raise ValueError("days phải lớn hơn 0")
    return [today - timedelta(days=offset) for offset in range(days - 1, -1, -1)]
