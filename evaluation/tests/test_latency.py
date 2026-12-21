from __future__ import annotations

import pytest

from evaluation.latency import percentile, summarize


def test_nearest_rank_on_known_series():
    series = [float(n) for n in range(1, 101)]  # 1..100
    assert percentile(series, 50) == 50.0
    assert percentile(series, 95) == 95.0
    assert percentile(series, 100) == 100.0
    assert percentile(series, 0) == 1.0


def test_order_independent_and_small_series():
    assert percentile([5.0, 1.0, 3.0], 50) == 3.0
    assert percentile([5.0, 1.0, 3.0], 95) == 5.0
    assert percentile([7.0], 95) == 7.0


def test_empty_and_invalid():
    assert percentile([], 50) is None
    assert summarize([]) == {"n": 0, "p50_s": None, "p95_s": None, "min_s": None, "max_s": None}
    with pytest.raises(ValueError):
        percentile([1.0], 101)


def test_summarize_reports_n_and_bounds():
    out = summarize([2.0, 4.0, 6.0, 8.0])
    assert (out["n"], out["p50_s"], out["p95_s"], out["min_s"], out["max_s"]) == (
        4,
        4.0,
        8.0,
        2.0,
        8.0,
    )
