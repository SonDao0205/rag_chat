"""Tính chỉ số từ kết quả các mẫu. Thuần hàm, không gọi mạng hay mô hình.

Mẫu số theo docs/REQUIREMENTS.md §5:
- Faithfulness và Answer Relevancy: mẫu cần trả lời (`expected_behavior=answer`) và có
  trạng thái cuối `answered`.
- Context Precision/Recall: mẫu có ngữ cảnh tham chiếu, loại mẫu `out_of_scope` và mẫu
  cần từ chối, và có ngữ cảnh trả về để chấm.
- Độ bao phủ = answered / cần trả lời. Từ chối nhầm = refused / cần trả lời.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from statistics import fmean
from typing import Any

from evaluation.dataset import Sample
from evaluation.records import ANSWERED, CLARIFICATION, ERROR, REFUSED, Outcome

METRIC_FAITHFULNESS = "faithfulness"
METRIC_RELEVANCY = "answer_relevancy"
METRIC_PRECISION = "context_precision"
METRIC_RECALL = "context_recall"
RAGAS_METRICS = (METRIC_FAITHFULNESS, METRIC_RELEVANCY, METRIC_PRECISION, METRIC_RECALL)


def ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def answer_metric_scope(samples: Sequence[Sample], outcomes: dict[str, Outcome]) -> list[str]:
    """sample_id đủ điều kiện chấm Faithfulness và Answer Relevancy."""
    return [
        s.sample_id
        for s in samples
        if s.needs_answer
        and s.sample_id in outcomes
        and outcomes[s.sample_id].final_status == ANSWERED
    ]


def context_eligible(sample: Sample) -> bool:
    """Mẫu thuộc phạm vi Context Precision/Recall (chưa xét đã có ngữ cảnh trả về hay chưa)."""
    return (
        bool(sample.reference_contexts)
        and bool(sample.reference_answer)
        and sample.category != "out_of_scope"
        and sample.expected_behavior != "refuse"
    )


def context_metric_scope(samples: Sequence[Sample], outcomes: dict[str, Outcome]) -> list[str]:
    """sample_id đủ điều kiện và có ngữ cảnh trả về để chấm Context Precision/Recall."""
    return [
        s.sample_id
        for s in samples
        if context_eligible(s)
        and s.sample_id in outcomes
        and outcomes[s.sample_id].contexts
        and outcomes[s.sample_id].final_status == ANSWERED
    ]


@dataclass(frozen=True, slots=True)
class MetricValue:
    """Một chỉ số: giá trị, mẫu số và lý do khi không đo được."""

    value: float | None
    n_scored: int
    n_total: int
    denominator: str
    reason: str | None = None
    zero_filled: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "value": self.value,
            "n_scored": self.n_scored,
            "n_total": self.n_total,
            "denominator": self.denominator,
            "reason": self.reason,
            "zero_filled": self.zero_filled,
        }


def mean_or_none(values: Iterable[float | None]) -> tuple[float | None, int]:
    kept = [v for v in values if v is not None]
    return (fmean(kept) if kept else None, len(kept))


def behavior_metrics(samples: Sequence[Sample], outcomes: dict[str, Outcome]) -> dict[str, Any]:
    """Độ bao phủ, từ chối nhầm/đúng, làm rõ và lỗi kỹ thuật theo nhãn mong đợi."""
    measured = [s for s in samples if s.sample_id in outcomes]
    need = [s for s in measured if s.expected_behavior == "answer"]
    refuse = [s for s in measured if s.expected_behavior == "refuse"]
    clarify = [s for s in measured if s.expected_behavior == "clarify"]

    def count(group: Sequence[Sample], status: str) -> int:
        return sum(1 for s in group if outcomes[s.sample_id].final_status == status)

    need_answered = count(need, ANSWERED)
    refused_correctly = count(refuse, REFUSED)
    asked_first = sum(1 for s in clarify if outcomes[s.sample_id].first_status == CLARIFICATION)
    return {
        "need_answer_total": len(need),
        "need_answer": {
            "answered": need_answered,
            "refused": count(need, REFUSED),
            "clarification_required": count(need, CLARIFICATION),
            "technical_error": count(need, ERROR),
        },
        "answer_coverage": ratio(need_answered, len(need)),
        "false_refusal_rate": ratio(count(need, REFUSED), len(need)),
        "correct_refusal": {
            "expected_refuse": len(refuse),
            "refused": refused_correctly,
            "rate": ratio(refused_correctly, len(refuse)),
            "answered_instead": count(refuse, ANSWERED),
            "clarification_instead": count(refuse, CLARIFICATION),
            "technical_error": count(refuse, ERROR),
        },
        "clarify": {
            "expected_clarify": len(clarify),
            "asked_first": asked_first,
            "rate": ratio(asked_first, len(clarify)),
            "answered_after": sum(
                1
                for s in clarify
                if outcomes[s.sample_id].first_status == CLARIFICATION
                and outcomes[s.sample_id].final_status == ANSWERED
            ),
            "answered_without_asking": count(clarify, ANSWERED)
            - sum(
                1
                for s in clarify
                if outcomes[s.sample_id].first_status == CLARIFICATION
                and outcomes[s.sample_id].final_status == ANSWERED
            ),
            "technical_error": count(clarify, ERROR),
        },
    }


def quality_metrics(
    samples: Sequence[Sample],
    outcomes: dict[str, Outcome],
    scores: dict[str, dict[str, float | None]],
    judged: dict[str, Sequence[str]],
) -> dict[str, MetricValue]:
    """Gộp điểm Ragas theo mẫu thành bốn chỉ số.

    `scores[metric][sample_id]` là điểm; `judged[metric]` là các sample_id đã gửi cho judge.
    Mẫu có điểm None (judge lỗi) không tính vào trung bình nhưng vẫn nằm trong n_total.
    """
    answer_scope = answer_metric_scope(samples, outcomes)
    need_total = sum(1 for s in samples if s.needs_answer and s.sample_id in outcomes)
    eligible = [s.sample_id for s in samples if context_eligible(s) and s.sample_id in outcomes]
    plan = {
        METRIC_FAITHFULNESS: (
            answer_scope,
            need_total,
            "mẫu cần trả lời có trạng thái answered",
            "không có mẫu cần trả lời nào nhận answered",
        ),
        METRIC_RELEVANCY: (
            answer_scope,
            need_total,
            "mẫu cần trả lời có trạng thái answered",
            "không có mẫu cần trả lời nào nhận answered",
        ),
        METRIC_PRECISION: (
            list(judged.get(METRIC_PRECISION, ())),
            len(eligible),
            "mẫu có ngữ cảnh tham chiếu, loại out_of_scope/refuse, có ngữ cảnh trả về",
            "không mẫu nào có cả ngữ cảnh tham chiếu và ngữ cảnh trả về",
        ),
        METRIC_RECALL: (
            list(judged.get(METRIC_RECALL, ())),
            len(eligible),
            "mẫu có ngữ cảnh tham chiếu, loại out_of_scope/refuse, có ngữ cảnh trả về",
            "không mẫu nào có cả ngữ cảnh tham chiếu và ngữ cảnh trả về",
        ),
    }
    result: dict[str, MetricValue] = {}
    for metric, (scope, total, denominator, empty_reason) in plan.items():
        per_sample = scores.get(metric, {})
        value, scored = mean_or_none(per_sample.get(sid) for sid in scope)
        reason = None
        if not scope:
            reason = empty_reason
        elif value is None:
            reason = "judge không trả điểm cho mẫu nào"
        zero_filled = None
        if metric in (METRIC_PRECISION, METRIC_RECALL) and total:
            zero_filled = sum(v for v in per_sample.values() if v is not None) / total
        result[metric] = MetricValue(value, scored, total, denominator, reason, zero_filled)
    return result


def error_stats(turn_statuses: Sequence[str]) -> dict[str, Any]:
    """Tỷ lệ lỗi kỹ thuật trên mọi lượt gọi `/chat` đã đo (sau retry/fallback của backend).

    Từ chối đúng nghiệp vụ và yêu cầu làm rõ không tính là lỗi.
    """
    errors = sum(1 for s in turn_statuses if s == ERROR)
    return {
        "requests": len(turn_statuses),
        "technical_errors": errors,
        "error_rate": ratio(errors, len(turn_statuses)),
    }
