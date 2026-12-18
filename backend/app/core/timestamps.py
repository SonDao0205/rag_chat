"""Mốc thời gian UTC và định dạng ISO 8601 dùng chung.

Hợp đồng quy định mốc thời gian trả về dạng ISO 8601 UTC với hậu tố Z,
ví dụ 2026-12-07T09:00:00Z. Hàm ở đây chuẩn hóa một chỗ cho mọi module.
"""

from __future__ import annotations

from datetime import UTC, datetime


def utc_now() -> datetime:
    """Thời điểm hiện tại theo UTC, có múi giờ."""
    return datetime.now(UTC)


def format_iso_utc(moment: datetime) -> str:
    """Đổi datetime sang chuỗi ISO 8601 UTC với hậu tố Z."""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
