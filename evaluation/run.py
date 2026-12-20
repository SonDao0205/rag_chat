"""`python -m evaluation.run --split dev|test --label X [--mock]`.

Mã thoát: 0 chạy xong (kết quả nghiệm thu nằm trong báo cáo); 1 chạy xong nhưng chỉ số không đạt
khi có `--fail-on-gates`; 2 thiếu cấu hình hoặc dữ liệu; 3 từ chối test set chưa đóng băng.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from typing import Any

from evaluation import citation as citation_module
from evaluation import config, latency, metering, metrics, report
from evaluation.dataset import (
    Dataset,
    DatasetError,
    check_split_allowed,
    load_dataset,
    read_version,
)
from evaluation.harness import running_app
from evaluation.judge import FakeJudge, Judge, RagasJudge, build_items
from evaluation.runner import latency_series, run_samples
from evaluation.thresholds import EXIT_FAILED, EXIT_NOT_FROZEN, EXIT_OK, EXIT_USAGE, MOCK_BANNER

DEFAULT_LATENCY_RUNS = 100
DEFAULT_SEED = 20260101
LABEL_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,48}$")


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="evaluation.run", description="Đánh giá RAG đầu cuối.")
    parser.add_argument("--split", choices=("dev", "test"), required=True)
    parser.add_argument("--label", required=True, help="nhãn lượt chạy (chữ, số, . _ -)")
    parser.add_argument("--mock", action="store_true", help="mô hình, embedder và judge giả")
    parser.add_argument("--latency-runs", type=int, default=DEFAULT_LATENCY_RUNS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="seed chọn mẫu rà trích dẫn")
    parser.add_argument("--data-dir", type=Path, default=config.DEFAULT_DATA_DIR)
    parser.add_argument("--pricing", type=Path, default=config.DEFAULT_PRICING)
    parser.add_argument("--out-dir", type=Path, default=config.RESULTS_DIR)
    parser.add_argument(
        "--fail-on-gates", action="store_true", help="thoát 1 nếu có chỉ số không đạt/chưa đo"
    )
    return parser.parse_args(argv)


def _say(message: str) -> None:
    print(message, flush=True)


def _fail(message: str, code: int) -> int:
    print(message, file=sys.stderr)
    return code


def ragas_version() -> str:
    try:
        return metadata.version("ragas")
    except metadata.PackageNotFoundError:
        return "chưa cài"


def _build_judge(mock: bool) -> Judge:
    return FakeJudge() if mock else RagasJudge(config.judge_settings())


def _unique_personas(dataset: Dataset) -> list[Any]:
    seen: dict[tuple[str, str | None], Any] = {}
    for sample in dataset.samples:
        seen.setdefault((sample.persona.role, sample.persona.cohort), sample.persona)
    return list(seen.values())


def _timestamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")


def execute(args: argparse.Namespace, dataset: Dataset, base_settings: Any) -> dict[str, Any]:
    """Chạy đo và trả báo cáo (chưa ghi ra đĩa)."""
    database_url = config.database_url()
    judge = _build_judge(args.mock)
    pricing = metering.Pricing.load(args.pricing)
    direct = [s for s in dataset.samples if s.category == "direct"]
    started = datetime.now(UTC)
    with running_app(
        dataset,
        _unique_personas(dataset),
        database_url=database_url,
        schema_prefix=config.schema_prefix(),
        mock=args.mock,
        base_settings=base_settings,
    ) as app:
        _say(f"Đã nạp {len(app.ingested)} phiên bản tài liệu.")
        outcomes = run_samples(
            app,
            dataset.samples,
            progress=lambda done, total: _say(f"  mẫu {done}/{total}") if done == total else None,
        )
        direct_seconds, direct_statuses = latency_series(app, direct, args.latency_runs)
        all_seconds, all_statuses = latency_series(app, dataset.samples, args.latency_runs)
        usage = app.ledger.snapshot()
        settings = app.settings

    turn_statuses = [t.status for o in outcomes.values() for t in o.turns]
    turn_statuses += direct_statuses + all_statuses
    judged_items = build_items(dataset.samples, outcomes)
    scores = judge.score(judged_items)
    quality = metrics.quality_metrics(
        dataset.samples,
        outcomes,
        scores,
        {key: [item.sample_id for item in items] for key, items in judged_items.items()},
    )
    behavior = metrics.behavior_metrics(dataset.samples, outcomes)
    errors = metrics.error_stats(turn_statuses)
    latency_block = {
        "runs": args.latency_runs,
        "method": "nearest-rank, tuần tự, mỗi lượt gọi /chat là một mốc đo",
        "direct": latency.summarize(direct_seconds),
        "all": latency.summarize(all_seconds),
    }
    requests = len(turn_statuses)
    cost = metering.cost_report(usage, pricing, requests=requests)

    return {
        "started": started,
        "quality": quality,
        "behavior": behavior,
        "errors": errors,
        "latency": latency_block,
        "cost": cost,
        "outcomes": outcomes,
        "judge": judge,
        "settings": settings,
    }


def environment_block(args: argparse.Namespace, settings: Any, judge: Judge) -> dict[str, Any]:
    return {
        "machine": config.machine_info(),
        "settings": config.masked_settings(settings),
        "judge": {"name": judge.name, "is_mock": judge.is_mock},
        "model": "mock-model" if args.mock else "xem settings (planner/generator/validator)",
    }


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if not LABEL_PATTERN.match(args.label):
        return _fail("--label chỉ gồm chữ, số, '.', '_', '-' (tối đa 48 ký tự).", EXIT_USAGE)
    if args.latency_runs < 0:
        return _fail("--latency-runs phải >= 0.", EXIT_USAGE)

    try:
        refusal = check_split_allowed(read_version(args.data_dir), args.split, mock=args.mock)
    except DatasetError as error:
        return _fail(str(error), EXIT_USAGE)
    if refusal:
        return _fail(refusal, EXIT_NOT_FROZEN)

    base_settings = None
    if not args.mock:
        try:
            base_settings = config.real_mode_settings()
            config.judge_settings()
        except config.EvalConfigError as error:
            return _fail(str(error), EXIT_USAGE)

    try:
        dataset = load_dataset(args.data_dir, args.split)
        result = execute(args, dataset, base_settings)
    except (DatasetError, config.EvalConfigError) as error:
        return _fail(str(error), EXIT_USAGE)

    out = args.out_dir / f"{_timestamp()}-{args.label}"
    out.mkdir(parents=True, exist_ok=False)
    review_path = out / "citation_review.csv"
    review_rows = citation_module.write_review(review_path, result["outcomes"], args.seed)
    review_samples = len(
        {r["sample_id"] for r in citation_module.review_rows(result["outcomes"], args.seed)}
    )

    judge: Judge = result["judge"]
    full = report.build_report(
        meta={
            "label": args.label,
            "mode": args.mock and "mock" or "real",
            "mock": args.mock,
            "split": args.split,
            "seed": args.seed,
            "started_at": result["started"].isoformat(timespec="seconds"),
            "ragas_version": ragas_version(),
            "judge": judge.name,
        },
        dataset={
            "dataset_version": dataset.version.dataset_version,
            "test_frozen": dataset.version.test_frozen,
            "frozen_key_note": dataset.version.key_discrepancy,
            "counts": dataset.counts(),
            "corpus_documents": len(dataset.manifest),
        },
        behavior=result["behavior"],
        quality=result["quality"],
        latency=result["latency"],
        errors=result["errors"],
        cost=result["cost"],
        environment=environment_block(args, result["settings"], judge),
        citation=None,
        citation_review={"file": review_path.name, "rows": review_rows, "samples": review_samples},
    )
    report.write_json(out / "report.json", full)
    report.write_markdown(out / "report.md", full)

    _say(f"Báo cáo: {out / 'report.md'}")
    _say(f"Dữ liệu:  {out / 'report.json'}")
    _say(f"Rà trích dẫn: {review_path}")
    if args.mock:
        _say(f"Lưu ý: {MOCK_BANNER}.")
    if args.fail_on_gates and not full["gates_passed"]:
        return EXIT_FAILED
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
