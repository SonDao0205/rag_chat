"""Fixture của bộ e2e P4-C: schema PostgreSQL riêng, ứng dụng FastAPI thật, mô hình giả.

Mỗi test có một schema `p4w3_<hex>` (DROP ... CASCADE ở teardown), thư mục runtime nằm
trong tmp_path và một chỉ mục Chroma riêng. Thiếu `TEST_DATABASE_URL` hoặc DB không kết nối
được thì test skip kèm lý do.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import ExitStack
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from app.core.migrate import MIGRATIONS_DIR, run_migrations
from helpers import E2EApp, Env, with_search_path

SCHEMA_PREFIX = "p4w3_"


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


@pytest.fixture
def env(test_database_url: str, tmp_path: Path) -> Iterator[Env]:
    schema = f"{SCHEMA_PREFIX}{uuid4().hex[:12]}"
    with psycopg.connect(test_database_url, autocommit=True) as connection:
        connection.execute(f'CREATE SCHEMA "{schema}"')
    stack = ExitStack()
    environment: Env | None = None
    try:
        dsn = with_search_path(test_database_url, schema)
        run_migrations(dsn, MIGRATIONS_DIR)
        environment = Env(dsn, tmp_path / "runtime", stack)
        yield environment
    finally:
        if environment is not None:
            environment.close()
        else:
            stack.close()
        with psycopg.connect(test_database_url, autocommit=True) as connection:
            connection.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')


@pytest.fixture
def app(env: Env) -> E2EApp:
    """Ứng dụng mặc định: admin đã cấp, đã đổi mật khẩu tạm và đăng nhập."""
    return env.start()
