"""Tiện ích test tài khoản trên schema riêng của P1-A.

Test dùng schema tách biệt trong TEST_DATABASE_URL để không chạm bảng của
worker khác hay database thật. Mỗi lần chuẩn bị, schema bị xoá và tạo lại.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest
from psycopg.conninfo import make_conninfo

from app.core.migrate import run_migrations
from tests.accounts.fakes import FakeHasher, FakeSessionRevoker

SCHEMA = "phase01_worker1_accounts"
MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations"


def schema_dsn(base_url: str) -> str:
    """DSN trỏ search_path vào schema riêng của worker."""
    return make_conninfo(base_url, options=f"-csearch_path={SCHEMA}")


def prepare_schema(base_url: str) -> str:
    with psycopg.connect(base_url, autocommit=True) as connection:
        connection.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
        connection.execute(f"CREATE SCHEMA {SCHEMA}")
    return schema_dsn(base_url)


@pytest.fixture
def hasher() -> FakeHasher:
    return FakeHasher()


@pytest.fixture
def sessions() -> FakeSessionRevoker:
    return FakeSessionRevoker()


def drop_schema(base_url: str) -> None:
    with psycopg.connect(base_url, autocommit=True) as connection:
        connection.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")


@pytest.fixture
def accounts_dsn(test_database_url: str) -> Iterator[str]:
    """Schema sạch đã áp migration 0001_accounts.sql."""
    dsn = prepare_schema(test_database_url)
    run_migrations(dsn, MIGRATIONS_DIR)
    try:
        yield dsn
    finally:
        drop_schema(test_database_url)


@pytest.fixture
def empty_dsn(test_database_url: str) -> Iterator[str]:
    """Schema sạch chưa áp migration, dùng để kiểm tra chính migration."""
    dsn = prepare_schema(test_database_url)
    try:
        yield dsn
    finally:
        drop_schema(test_database_url)
