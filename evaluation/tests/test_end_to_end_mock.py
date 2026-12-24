"""Chạy thật đường ống mock qua `create_app` trên schema PostgreSQL tạm. Skip khi không có DB."""

from __future__ import annotations

import json
from dataclasses import replace

import psycopg
from app.core.config import load_settings

from evaluation import run
from evaluation.dataset import load_dataset
from evaluation.harness import MOCK_TAU1, running_app
from evaluation.runner import ask

from .conftest import FIXTURES


def test_mock_run_end_to_end_writes_report_and_cleans_schema(database_url, tmp_path, monkeypatch):
    monkeypatch.setenv("EVAL_DATABASE_URL", database_url)
    monkeypatch.setenv("EVAL_SCHEMA_PREFIX", "p4w2_t_")
    code = run.main(
        [
            *("--split", "dev", "--label", "e2e", "--mock", "--latency-runs", "4"),
            *("--data-dir", str(FIXTURES), "--out-dir", str(tmp_path)),
        ]
    )
    assert code == 0
    (out,) = list(tmp_path.glob("*-e2e"))
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert report["banner"] == "mock, không phải số đo chất lượng"
    assert report["behavior"]["correct_refusal"]["rate"] == 1.0
    assert report["behavior"]["clarify"]["asked_first"] == 1
    assert report["errors"]["technical_errors"] == 0
    assert report["quality"]["faithfulness"]["n_scored"] == 5
    assert report["latency"]["direct"]["n"] == 4
    assert (out / "citation_review.csv").is_file()
    assert "mock, không phải số đo chất lượng" in (out / "report.md").read_text(encoding="utf-8")
    with psycopg.connect(database_url) as connection:
        left = connection.execute(
            "SELECT count(*) FROM information_schema.schemata WHERE schema_name LIKE 'p4w2_t_%'"
        ).fetchone()
    assert left == (0,)


def test_app_starts_from_real_mode_base_settings(database_url):
    """Chế độ thật truyền `base_settings` (từ backend/.env): app phải khởi động và trả lời được."""
    dataset = load_dataset(FIXTURES, "dev")
    sample = next(s for s in dataset.samples if s.sample_id == "fx-d001")
    base = load_settings(_env_file=None, database_url=database_url, retrieval_tau1=MOCK_TAU1)
    with running_app(
        dataset,
        [sample.persona],
        database_url=database_url,
        schema_prefix="p4w2_t_",
        mock=True,
        base_settings=base,
    ) as app:
        assert ask(app, sample).final_status == "answered"


def test_persona_visibility_lecturer_only_document(database_url):
    dataset = load_dataset(FIXTURES, "dev")
    by_id = {s.sample_id: s for s in dataset.samples}
    lecturer = by_id["fx-d003"]
    student = replace(lecturer, persona=by_id["fx-d001"].persona)
    personas = [lecturer.persona, student.persona]
    with running_app(
        dataset, personas, database_url=database_url, schema_prefix="p4w2_t_", mock=True
    ) as app:
        assert ask(app, lecturer).final_status == "answered"
        assert ask(app, student).final_status != "answered"
