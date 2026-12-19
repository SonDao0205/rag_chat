"""Bộ đếm lượt hỏi cho GET /admin/stats (P3-G.5)."""

from __future__ import annotations

from app.core.db import DbConnection
from app.stats.collectors import CollectorRegistry
from app.stats.repository import increment_metric
from app.stats.vietnam_day import vietnam_today

QUESTIONS_METRIC = "questions"


def register_question_collector(collectors: CollectorRegistry) -> None:
    """Đánh dấu bộ đếm questions là registered. Người ghép gọi khi dựng module chat."""
    collectors.register(QUESTIONS_METRIC)


def count_question(connection: DbConnection) -> None:
    """Cộng một lượt hỏi vào ngày Việt Nam hôm nay."""
    increment_metric(connection, stat_date=vietnam_today(), metric=QUESTIONS_METRIC)
