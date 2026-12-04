"""Fixture dùng chung cho test backend.

Test cần PostgreSQL đọc TEST_DATABASE_URL từ môi trường và skip có
thông báo khi thiếu biến hoặc DB không kết nối được.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, load_settings
from app.main import create_app


def make_settings(tmp_path: Path, **overrides: object) -> Settings:
    """Settings hợp lệ cho test, thư mục runtime nằm trong tmp_path."""
    values: dict[str, object] = {
        "database_url": "postgresql://localhost:5432/rag_chat_test",
        "chroma_path": tmp_path / "chroma",
        "temp_dir": tmp_path / "tmp",
        "uploads_dir": tmp_path / "uploads",
        "_env_file": None,
    }
    values.update(overrides)
    return load_settings(**values)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return make_settings(tmp_path)


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def test_database_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL", "").strip()
    if not url:
        pytest.skip("Thiếu TEST_DATABASE_URL, bỏ qua test cần PostgreSQL.")
    try:
        with psycopg.connect(url, connect_timeout=3) as connection:
            connection.execute("SELECT 1")
    except psycopg.Error as exc:
        pytest.skip(f"Không kết nối được TEST_DATABASE_URL: {exc}")
    return url
