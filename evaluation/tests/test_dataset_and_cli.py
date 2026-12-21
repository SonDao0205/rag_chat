from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from evaluation import config, run
from evaluation.dataset import DatasetError, check_split_allowed, load_dataset, read_version
from evaluation.thresholds import EXIT_NOT_FROZEN, EXIT_USAGE

from .conftest import FIXTURES

REAL_ENV = [
    "MODEL_API_BASE_URL",
    "MODEL_API_KEY",
    "PLANNER_MODEL",
    "GENERATOR_MODEL",
    "VALIDATOR_MODEL",
    *config.JUDGE_ENV,
]


def data_dir(tmp_path: Path, **version: object) -> Path:
    target = tmp_path / f"data{len(list(tmp_path.glob('data*')))}"
    shutil.copytree(FIXTURES, target)
    current = json.loads((target / "VERSION.json").read_text(encoding="utf-8"))
    current.pop("frozen", None)
    current.update(version)
    (target / "VERSION.json").write_text(json.dumps(current), encoding="utf-8")
    return target


@pytest.mark.parametrize(
    ("version", "frozen"),
    [
        ({"frozen": True}, True),
        ({"test_frozen": True}, True),
        ({"frozen": False}, False),
        ({"test_frozen": False, "frozen": True}, False),
        ({}, False),
    ],
)
def test_frozen_accepts_both_keys_and_is_strict(tmp_path, version, frozen):
    assert read_version(data_dir(tmp_path, **version)).test_frozen is frozen


def test_key_discrepancy_is_reported_for_w1_key(tmp_path):
    note = read_version(data_dir(tmp_path, frozen=True)).key_discrepancy
    assert note and "frozen" in note
    assert read_version(data_dir(tmp_path, test_frozen=True)).key_discrepancy is None


def test_test_split_refused_when_not_frozen_unless_mock(tmp_path):
    version = read_version(data_dir(tmp_path, test_frozen=False))
    assert check_split_allowed(version, "test", mock=False)
    assert check_split_allowed(version, "test", mock=True) is None
    assert check_split_allowed(version, "dev", mock=False) is None


def test_cli_refuses_unfrozen_test_split_with_nonzero_exit(tmp_path, capsys):
    root = data_dir(tmp_path, test_frozen=False)
    code = run.main(["--split", "test", "--label", "x", "--data-dir", str(root)])
    assert code == EXIT_NOT_FROZEN
    assert "test_frozen" in capsys.readouterr().err


def test_cli_real_mode_missing_env_exits_2_and_names_vars_not_values(tmp_path, monkeypatch, capsys):
    for name in REAL_ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("MODEL_API_KEY", "super-secret-value")
    code = run.main(["--split", "dev", "--label", "x", "--data-dir", str(data_dir(tmp_path))])
    err = capsys.readouterr().err
    assert code == EXIT_USAGE
    assert "MODEL_API_BASE_URL" in err
    assert "super-secret-value" not in err


def test_cli_real_mode_missing_judge_env_exits_2(tmp_path, monkeypatch, capsys):
    for name in config.JUDGE_ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("MODEL_API_BASE_URL", "http://127.0.0.1:9/v1")
    monkeypatch.setenv("MODEL_API_KEY", "k")
    for name in ("PLANNER_MODEL", "GENERATOR_MODEL", "VALIDATOR_MODEL"):
        monkeypatch.setenv(name, "m")
    code = run.main(["--split", "dev", "--label", "x", "--data-dir", str(data_dir(tmp_path))])
    assert code == EXIT_USAGE
    assert "EVAL_JUDGE_BASE_URL" in capsys.readouterr().err


def test_cli_rejects_bad_label(tmp_path, capsys):
    assert run.main(["--split", "dev", "--label", "../x", "--mock"]) == EXIT_USAGE


def test_fixture_dataset_loads_with_contract_fields(fixture_dataset):
    counts = fixture_dataset.counts()
    assert counts["total"] == 8
    assert set(counts["by_category"]) == {"direct", "synthesis", "out_of_scope", "ambiguous"}


def test_loader_rejects_unknown_category(tmp_path):
    root = data_dir(tmp_path)
    row = json.loads((root / "dev.jsonl").read_text(encoding="utf-8").splitlines()[0])
    row["category"] = "other"
    (root / "dev.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
    with pytest.raises(DatasetError, match="category"):
        load_dataset(root, "dev")


def test_masked_settings_hides_key_and_url_path():
    settings = config.load_settings(
        _env_file=None,
        database_url="postgresql://localhost:5432/x",
        auth_jwt_secret="k" * 40,
        model_api_key="sk-secret",
        model_api_base_url="https://api.example.com/v1/secret-path",
    )
    masked = config.masked_settings(settings)
    assert masked["model_api_key"] == "***"
    assert masked["model_api_base_url"] == "https://api.example.com"
    assert "sk-secret" not in json.dumps(masked)
