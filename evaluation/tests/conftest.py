"""Fixture dùng chung. Dữ liệu mẫu nằm ở `evaluation/tests/fixtures` (không phải bộ của W1)."""

from __future__ import annotations

import os
from pathlib import Path

import psycopg
import pytest

from evaluation.dataset import Dataset, load_dataset

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def fixture_dataset() -> Dataset:
    return load_dataset(FIXTURES, "dev", bundled_fixture=True)


@pytest.fixture(scope="session")
def database_url() -> str:
    url = os.environ.get("EVAL_DATABASE_URL") or os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("cần TEST_DATABASE_URL hoặc EVAL_DATABASE_URL")
    try:
        psycopg.connect(url, connect_timeout=3).close()
    except psycopg.Error:
        pytest.skip("không kết nối được PostgreSQL")
    return url
