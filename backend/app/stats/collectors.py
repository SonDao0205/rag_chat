"""Đăng ký bộ thu thập số liệu cho GET /admin/stats.

Ba bộ đếm theo hợp đồng là questions do module chat ghi, ingestions và
ingestion_errors do module documents ghi. Phase 01 chưa có hai module đó
nên trạng thái mặc định là not_registered. Module P2-E.4 và P3-G.5 gọi
register_collector sau khi khởi tạo để chuyển trạng thái sang registered
và có chỗ ghi bộ đếm qua app.stats.repository.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal

CollectorStatus = Literal["registered", "not_registered"]


@dataclass(frozen=True)
class CollectorDefinition:
    """Tên bộ đếm, module sở hữu và trạng thái đăng ký."""

    metric: str
    module: str


DEFAULT_COLLECTORS: Final[tuple[CollectorDefinition, ...]] = (
    CollectorDefinition(metric="questions", module="chat"),
    CollectorDefinition(metric="ingestions", module="documents"),
    CollectorDefinition(metric="ingestion_errors", module="documents"),
)

STAT_METRICS: Final[tuple[str, ...]] = tuple(item.metric for item in DEFAULT_COLLECTORS)


class CollectorRegistry:
    """Theo dõi bộ thu thập nào đã sẵn sàng ghi số liệu."""

    def __init__(self) -> None:
        self._registered: set[str] = set()

    def register(self, metric: str) -> None:
        if metric not in STAT_METRICS:
            raise ValueError(f"Bộ đếm không hợp lệ: {metric}")
        self._registered.add(metric)

    def status(self, metric: str) -> CollectorStatus:
        return "registered" if metric in self._registered else "not_registered"

    def as_payload(self) -> dict[str, dict[str, str]]:
        """Dựng khối collectors đúng hình dạng hợp đồng."""
        return {
            item.metric: {"module": item.module, "status": self.status(item.metric)}
            for item in DEFAULT_COLLECTORS
        }
