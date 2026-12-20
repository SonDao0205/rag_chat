"""Schema thật (chạy đủ migration) cho test mã làm rõ."""

from __future__ import annotations

from collections.abc import Iterator
from uuid import uuid4

import psycopg
import pytest

from app.core.migrate import MIGRATIONS_DIR, run_migrations
from tests.w2_db import seed_account, with_search_path


@pytest.fixture
def schema_dsn(test_database_url: str) -> Iterator[str]:
    schema = f"clar_{uuid4().hex[:12]}"
    with psycopg.connect(test_database_url, autocommit=True) as connection:
        connection.execute(f'CREATE SCHEMA "{schema}"')
    dsn = with_search_path(test_database_url, schema)
    run_migrations(dsn, MIGRATIONS_DIR)
    with psycopg.connect(dsn, autocommit=True) as seed:
        seed_account(seed, user_id="usr_a", email="a.mau@example.com")
        seed_account(seed, user_id="usr_b", email="b.mau@example.com")
    try:
        yield dsn
    finally:
        with psycopg.connect(test_database_url, autocommit=True) as connection:
            connection.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')


@pytest.fixture
def connection(schema_dsn: str) -> Iterator[psycopg.Connection[tuple[object, ...]]]:
    with psycopg.connect(schema_dsn, autocommit=True) as conn:
        yield conn
