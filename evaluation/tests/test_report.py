from __future__ import annotations

from typing import Any

import pytest

from evaluation.metrics import MetricValue, behavior_metrics
from evaluation.records import ANSWERED, REFUSED
from evaluation.report import build_report, render_markdown

from .test_metrics import outcome, sample


def report_with_refused(need_answer: int, refused: int) -> dict[str, Any]:
    """Mọi cổng khác đều đạt, nên `gates_passed` chỉ phụ thuộc tỷ lệ từ chối nhầm."""
    samples = [sample(f"a{i}", "direct", "answer") for i in range(need_answer)]
    samples.append(sample("r1", "out_of_scope", "refuse", ctx=False))
    outcomes = {
        s.sample_id: outcome(s, REFUSED if i < refused else ANSWERED)
        for i, s in enumerate(samples[:-1])
    }
    outcomes["r1"] = outcome(samples[-1], REFUSED)
    quality = {
        key: MetricValue(1.0, 1, 1, "mẫu thử")
        for key in ("faithfulness", "answer_relevancy", "context_precision", "context_recall")
    }
    timing = {"p50_s": 1.0, "p95_s": 2.0, "n": 1}
    return build_report(
        meta={
            "mock": False,
            "label": "gate",
            "started_at": "-",
            "mode": "real",
            "split": "dev",
            "seed": 1,
            "ragas_version": "-",
            "judge": "-",
        },
        dataset={"dataset_version": "t", "test_frozen": False, "counts": {"total": len(samples)}},
        behavior=behavior_metrics(samples, outcomes),
        quality=quality,
        latency={"runs": 1, "direct": timing, "all": timing},
        errors={"technical_errors": 0, "requests": len(samples), "error_rate": 0.0},
        cost={
            "pricing_note": "-",
            "currency": "USD",
            "roles": {},
            "total": {"input_tokens": 0, "output_tokens": 0, "cost": 0},
        },
        environment={},
        citation={"accuracy": 1.0},
        citation_review={"file": "citation_review.csv", "rows": 0, "samples": 0},
    )


@pytest.mark.parametrize(
    ("need_answer", "refused", "shown", "mark", "passed"),
    [
        (11, 1, "9.1%", "đạt", True),
        (10, 1, "10.0%", "KHÔNG ĐẠT", False),
        (30, 3, "10.0%", "KHÔNG ĐẠT", False),
        (9, 1, "11.1%", "KHÔNG ĐẠT", False),
        (0, 0, "chưa đo được", "chưa đo được", False),
    ],
)
def test_false_refusal_gate_requires_strictly_below_ten_percent(
    need_answer, refused, shown, mark, passed
):
    report = report_with_refused(need_answer, refused)

    assert report["gates_passed"] is passed
    row = f"| Từ chối nhầm | {shown} | < 10% (đề xuất) | {mark} |"
    assert row in render_markdown(report).splitlines()
    if need_answer == 0:
        assert report["unmeasured"]["false_refusal_rate"] == "bộ dữ liệu không có mẫu cần trả lời"
    else:
        assert "false_refusal_rate" not in report["unmeasured"]
