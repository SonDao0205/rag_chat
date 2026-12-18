"""Dựng phản hồi GET /admin/stats theo hợp đồng admin.stats.

Khung 7 ngày Việt Nam gồm hôm nay, ngày thiếu dữ liệu điền 0. Không nhận
tham số lọc ngày. Khối collectors phân biệt registered và not_registered,
mặc định chat và documents chưa đăng ký ở Phase 01.
"""

from __future__ import annotations

from datetime import date

from app.core.db import DbConnection
from app.core.timestamps import format_iso_utc, utc_now
from app.stats.accounts_reader import AccountStatsReader, SqlAccountStatsReader
from app.stats.collectors import STAT_METRICS, CollectorRegistry
from app.stats.documents import DocumentStatsProvider, EmptyDocumentStatsProvider
from app.stats.repository import read_daily
from app.stats.vietnam_day import DAILY_WINDOW_DAYS, daily_window, vietnam_today

TIMEZONE_NAME = "Asia/Ho_Chi_Minh"


class StatsService:
    """Ghép bộ đếm theo ngày, số tài khoản và trạng thái bộ thu thập."""

    def __init__(
        self,
        *,
        collectors: CollectorRegistry | None = None,
        accounts: AccountStatsReader | None = None,
        documents: DocumentStatsProvider | None = None,
        days: int = DAILY_WINDOW_DAYS,
    ) -> None:
        self._collectors = collectors if collectors is not None else CollectorRegistry()
        self._accounts = accounts if accounts is not None else SqlAccountStatsReader()
        self._documents = documents if documents is not None else EmptyDocumentStatsProvider()
        self._days = days

    @property
    def collectors(self) -> CollectorRegistry:
        return self._collectors

    def build(self, connection: DbConnection, today: date | None = None) -> dict[str, object]:
        """Dựng toàn bộ body 200 của admin.stats."""
        end_date = today if today is not None else vietnam_today()
        window = daily_window(end_date, self._days)
        stored = read_daily(connection, window[0], window[-1])
        items: list[dict[str, object]] = []
        totals: dict[str, int] = dict.fromkeys(STAT_METRICS, 0)
        for stat_date in window:
            values = stored.get(stat_date, {})
            row: dict[str, object] = {"stat_date": stat_date.isoformat()}
            for metric in STAT_METRICS:
                amount = int(values.get(metric, 0))
                row[metric] = amount
                totals[metric] += amount
            items.append(row)
        accounts = self._accounts.read_counts(connection)
        documents = self._documents.read_counts(connection)
        return {
            "generated_at": format_iso_utc(utc_now()),
            "timezone": TIMEZONE_NAME,
            "daily": {
                "from": window[0].isoformat(),
                "to": window[-1].isoformat(),
                "items": items,
                "totals": totals,
            },
            "collectors": self._collectors.as_payload(),
            "accounts": accounts.as_payload(),
            "documents": documents.as_payload(),
        }
