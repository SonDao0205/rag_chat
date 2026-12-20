"""Nạp check.py theo đường dẫn tệp (evaluation/ không phải package)."""

from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[2] / "dataset_tools"
ROOT = TOOLS.parents[1]


def _load(name: str):
    sys.path.insert(0, str(TOOLS))
    spec = importlib.util.spec_from_file_location(f"dataset_{name}", TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[f"dataset_{name}"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def check():
    return _load("check")


@pytest.fixture()
def data_dir(tmp_path: Path) -> Path:
    """Bản sao dữ liệu thật; manifest vẫn trỏ về kho tài liệu thật qua --root."""
    target = tmp_path / "data"
    target.mkdir()
    for name in ("dev.jsonl", "test.jsonl", "corpus_manifest.json"):
        shutil.copy(ROOT / "evaluation" / "data" / name, target / name)
    return target
