from __future__ import annotations

import pytest

from evaluation.dataset import Persona, ReferenceContext, Sample
from evaluation.metrics import (
    METRIC_FAITHFULNESS,
    METRIC_PRECISION,
    answer_metric_scope,
    behavior_metrics,
    error_stats,
    quality_metrics,
)
from evaluation.records import ANSWERED, CLARIFICATION, ERROR, REFUSED, Outcome


def sample(sid: str, category: str, behavior: str, *, ctx: bool = True) -> Sample:
    return Sample(
        sample_id=sid,
        question="q",
        category=category,
        expected_behavior=behavior,
        persona=Persona("student", "K2022"),
        as_of_date=None,
        reference_answer="ref" if ctx else "",
        reference_contexts=(ReferenceContext("d", "1", "l", "t"),) if ctx else (),
        expected_citation_doc_ids=(),
        notes="",
    )


def outcome(sample: Sample, final: str, *, first: str | None = None, contexts: int = 1) -> Outcome:
    return Outcome(
        sample_id=sample.sample_id,
        category=sample.category,
        expected_behavior=sample.expected_behavior,
        first_status=first or final,
        final_status=final,
        answer="a [1]" if final == ANSWERED else "",
        contexts=["c"] * contexts if final == ANSWERED else [],
    )


@pytest.fixture
def mix() -> tuple[list[Sample], dict[str, Outcome]]:
    samples = [
        sample("a1", "direct", "answer"),
        sample("a2", "direct", "answer"),
        sample("a3", "synthesis", "answer"),
        sample("a4", "synthesis", "answer"),
        sample("a5", "direct", "answer"),
        sample("r1", "out_of_scope", "refuse", ctx=False),
        sample("r2", "out_of_scope", "refuse", ctx=False),
        sample("c1", "ambiguous", "clarify"),
    ]
    results = {
        "a1": outcome(samples[0], ANSWERED),
        "a2": outcome(samples[1], ANSWERED),
        "a3": outcome(samples[2], REFUSED),
        "a4": outcome(samples[3], ERROR),
        "a5": outcome(samples[4], CLARIFICATION),
        "r1": outcome(samples[5], REFUSED),
        "r2": outcome(samples[6], ANSWERED),
        "c1": outcome(samples[7], ANSWERED, first=CLARIFICATION),
    }
    return samples, results


def test_coverage_and_false_refusal_use_need_answer_denominator(mix):
    samples, results = mix
    b = behavior_metrics(samples, results)
    assert b["need_answer_total"] == 5
    assert b["need_answer"] == {
        "answered": 2,
        "refused": 1,
        "clarification_required": 1,
        "technical_error": 1,
    }
    assert b["answer_coverage"] == pytest.approx(2 / 5)
    assert b["false_refusal_rate"] == pytest.approx(1 / 5)


def test_correct_refusal_rate_counts_only_refuse_labelled(mix):
    samples, results = mix
    cr = behavior_metrics(samples, results)["correct_refusal"]
    assert cr["expected_refuse"] == 2
    assert cr["rate"] == pytest.approx(0.5)
    assert cr["answered_instead"] == 1


def test_clarify_group_tracks_first_turn_and_answer_after(mix):
    samples, results = mix
    cl = behavior_metrics(samples, results)["clarify"]
    assert cl["asked_first"] == 1
    assert cl["answered_after"] == 1
    assert cl["answered_without_asking"] == 0


def test_answer_scope_excludes_non_answered_and_non_need(mix):
    samples, results = mix
    # r2 trả lời nhưng nhãn là refuse; c1 nhãn clarify: cả hai ngoài phạm vi Faithfulness
    assert answer_metric_scope(samples, results) == ["a1", "a2"]


def test_faithfulness_not_measurable_when_nothing_answered():
    s = sample("a1", "direct", "answer")
    results = {"a1": outcome(s, REFUSED)}
    quality = quality_metrics([s], results, {}, {})
    value = quality[METRIC_FAITHFULNESS]
    assert value.value is None
    assert value.n_scored == 0
    assert value.n_total == 1
    assert value.reason


def test_quality_means_only_scored_samples_and_zero_fill_is_reported(mix):
    samples, results = mix
    scores = {
        METRIC_FAITHFULNESS: {"a1": 1.0, "a2": 0.5},
        METRIC_PRECISION: {"a1": 0.8, "a2": None},
    }
    judged = {METRIC_PRECISION: ["a1", "a2"]}
    quality = quality_metrics(samples, results, scores, judged)
    assert quality[METRIC_FAITHFULNESS].value == pytest.approx(0.75)
    precision = quality[METRIC_PRECISION]
    assert precision.value == pytest.approx(0.8)
    assert precision.n_scored == 1
    # mẫu số tổng = mẫu đủ điều kiện (a1..a5, c1; loại out_of_scope)
    assert precision.n_total == 6
    assert precision.zero_filled == pytest.approx(0.8 / 6)


def test_out_of_scope_samples_never_enter_context_denominator(mix):
    samples, results = mix
    quality = quality_metrics(samples, results, {}, {METRIC_PRECISION: ["a1"]})
    assert quality[METRIC_PRECISION].n_total == 6


def test_error_rate_ignores_refusals_and_clarifications():
    stats = error_stats([ANSWERED, REFUSED, CLARIFICATION, ERROR, ANSWERED])
    assert stats == {"requests": 5, "technical_errors": 1, "error_rate": 0.2}
    assert error_stats([])["error_rate"] is None
