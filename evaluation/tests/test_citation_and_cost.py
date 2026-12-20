from __future__ import annotations

import asyncio
import csv

import pytest
from app.models import ChatMessage, ModelRole

from evaluation import citation, citation_score, config
from evaluation.metering import (
    MeteredModel,
    Pricing,
    UsageLedger,
    cost_report,
    estimate_tokens,
)
from evaluation.mock import MockModel
from evaluation.records import ANSWERED, Outcome


def outcomes(n: int) -> dict[str, Outcome]:
    return {
        f"s{i:03d}": Outcome(
            sample_id=f"s{i:03d}",
            category="direct",
            expected_behavior="answer",
            first_status=ANSWERED,
            final_status=ANSWERED,
            answer="Câu một [1]. Câu hai [2].",
            citations=[
                {"chunk_id": "c1", "title": "T", "doc_id": "d", "version": "1", "excerpt": "e"},
                {"chunk_id": "c2", "title": "T", "doc_id": "d", "version": "1", "excerpt": "e"},
            ],
        )
        for i in range(n)
    }


def test_review_sample_is_deterministic_and_capped_at_30():
    data = outcomes(80)
    first = citation.pick_samples(data, seed=7)
    assert len(first) == 30
    assert first == citation.pick_samples(dict(reversed(list(data.items()))), seed=7)
    assert first != citation.pick_samples(data, seed=8)


def test_claim_matches_marker_sentence():
    assert "Câu hai" in citation.claim_for("Câu một [1]. Câu hai [2].", 2)
    assert "Câu một" in citation.claim_for("Câu một [1]. Câu hai [2].", 1)


def test_csv_columns_and_empty_correct(tmp_path):
    path = tmp_path / "r.csv"
    rows = citation.write_review(path, outcomes(3), seed=1)
    assert rows == 6
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        data = list(reader)
    assert reader.fieldnames == list(citation.COLUMNS)
    assert {"main_claim", "chunk_id", "document", "location", "correct"} <= set(reader.fieldnames)
    assert all(row["correct"] == "" for row in data)


def test_score_review_share_of_correct_claims(tmp_path):
    path = tmp_path / "r.csv"
    citation.write_review(path, outcomes(5), seed=1)
    with path.open(encoding="utf-8-sig", newline="") as handle:
        data = list(csv.DictReader(handle))
    marks = ["đúng"] * 7 + ["sai"] * 2 + [""]
    for row, mark in zip(data, marks, strict=True):
        row["correct"] = mark
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=citation.COLUMNS)
        writer.writeheader()
        writer.writerows(data)
    result = citation.score_review(path)
    assert (result["correct"], result["wrong"], result["blank"]) == (7, 2, 1)
    assert result["accuracy"] == pytest.approx(7 / 9)
    assert result["complete"] is False
    assert citation_score.main([str(path)]) == 1  # 77,8% < 95%


def test_score_review_empty_is_not_measurable(tmp_path):
    path = tmp_path / "r.csv"
    citation.write_review(path, outcomes(2), seed=1)
    assert citation.score_review(path)["accuracy"] is None


def test_estimate_tokens_is_ceil_chars_over_three():
    assert estimate_tokens("") == 0
    assert estimate_tokens("abcd") == 2
    assert estimate_tokens("abc") == 1


def test_metered_model_records_per_role_and_failures():
    asyncio.run(_metered_scenario())


async def _metered_scenario():
    ledger = UsageLedger()
    metered = MeteredModel(MockModel(), ledger)
    msg = [ChatMessage("user", "Khóa áp dụng: K\nCâu hỏi: học phí")]
    await metered.complete(ModelRole.PLANNER, msg)
    await metered.complete(ModelRole.PLANNER, msg)
    usage = ledger.snapshot()
    assert usage["planner"].calls == 2
    assert usage["planner"].input_tokens == 2 * estimate_tokens(msg[0].content)
    assert usage["planner"].output_tokens > 0
    assert usage["generator"].calls == 0

    class Boom:
        async def complete(self, *args, **kwargs):
            raise RuntimeError("x")

    with pytest.raises(RuntimeError):
        await MeteredModel(Boom(), ledger).complete(ModelRole.VALIDATOR, msg)
    assert ledger.snapshot()["validator"].failed_calls == 1


def test_cost_zero_with_note_when_unpriced_and_computed_when_priced(tmp_path):
    ledger = UsageLedger()
    ledger.record(
        "generator", input_tokens=2_000_000, output_tokens=500_000, fallback=True, failed=False
    )
    unpriced = Pricing.load(config.DEFAULT_PRICING)
    report = cost_report(ledger.snapshot(), unpriced, requests=2)
    assert report["priced"] is False
    assert report["pricing_note"] == "chưa có đơn giá"
    assert report["total"]["cost"] == 0
    assert report["roles"]["generator"]["fallback_calls"] == 1

    path = tmp_path / "p.json"
    path.write_text(
        '{"currency":"USD","unit_tokens":1000000,"roles":{"generator":{"input":1.0,"output":4.0}}}',
        encoding="utf-8",
    )
    priced = cost_report(ledger.snapshot(), Pricing.load(path), requests=2)
    assert priced["roles"]["generator"]["cost"] == pytest.approx(4.0)
    assert priced["total"]["cost_per_request"] == pytest.approx(2.0)
