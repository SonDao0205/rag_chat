"""Đọc và ghi bộ đếm thống kê trong PostgreSQL.

Ghi bộ đếm dùng upsert cộng dồn nguyên tử trên khóa chính
(stat_date, metric), an toàn khi nhiều request gọi đồng thời. Đọc theo
khung ngày một lần để dựng phản hồi không phát sinh N+1.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from app.core.db import DbConnection
from app.stats.collectors import STAT_METRICS


@dataclass(frozen=True)
class DailyRow:
    stat_date: date
    values: dict[str, int] = field(default_factory=dict)


def increment_metric(
    connection: DbConnection,
    *,
    stat_date: date,
    metric: str,
    amount: int = 1,
) -> int:
    """Cộng amount vào bộ đếm của ngày và metric, trả giá trị sau khi cộng."""
    if metric not in STAT_METRICS:
        raise ValueError(f"Bộ đếm không hợp lệ: {metric}")
    if amount <= 0:
        raise ValueError("amount phải lớn hơn 0")
    row = connection.execute(
        """
        INSERT INTO admin_stats_daily (stat_date, metric, value)
        VALUES (%s, %s, %s)
        ON CONFLICT (stat_date, metric)
        DO UPDATE SET value = admin_stats_daily.value + EXCLUDED.value,
                      updated_at = now()
        RETURNING value
        """,
        (stat_date, metric, amount),
    ).fetchone()
    if row is None:
        raise RuntimeError("Upsert bộ đếm không trả giá trị.")
    return int(row[0])


def read_daily(
    connection: DbConnection,
    from_date: date,
    to_date: date,
) -> dict[date, dict[str, int]]:
    """Đọc các dòng bộ đếm trong khoảng ngày, gồm hai đầu."""
    rows = connection.execute(
        """
        SELECT stat_date, metric, value
        FROM admin_stats_daily
        WHERE stat_date BETWEEN %s AND %s
        """,
        (from_date, to_date),
    ).fetchall()
    result: dict[date, dict[str, int]] = {}
    for stat_date, metric, value in rows:
        result.setdefault(stat_date, {})[str(metric)] = int(value)
    return result
