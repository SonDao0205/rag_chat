"""Phân vị độ trễ theo nearest-rank: phần tử thứ ceil(p/100 * n) của chuỗi đã sắp xếp."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any


def percentile(values: Sequence[float], p: float) -> float | None:
    """Phân vị p (0–100) theo nearest-rank; None khi chuỗi rỗng."""
    if not 0 <= p <= 100:
        raise ValueError("p phải trong [0, 100]")
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(p / 100 * len(ordered)))
    return ordered[rank - 1]


def summarize(values: Sequence[float]) -> dict[str, Any]:
    """p50, p95, min, max, số mẫu của một chuỗi giây."""
    return {
        "n": len(values),
        "p50_s": percentile(values, 50),
        "p95_s": percentile(values, 95),
        "min_s": min(values) if values else None,
        "max_s": max(values) if values else None,
    }
