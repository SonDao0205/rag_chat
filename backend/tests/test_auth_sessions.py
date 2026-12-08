"""Kiểm tra kho phiên xác thực trên PostgreSQL kiểm thử."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path

import psycopg
import pytest

from app.auth import sessions
from tests.w2_db import (
    ACCOUNTS_DDL,
    run_worker_migrations,
    seed_account,
    worker_schema,
)


@pytest.fixture
def worker_db(
    test_database_url: str, tmp_path: Path
) -> Iterator[psycopg.Connection[tuple[object, ...]]]:
    """Schema riêng đã có bảng accounts, auth_sessions và admin_stats_daily."""
    with (
        worker_schema(test_database_url) as (_schema, dsn),
        psycopg.connect(dsn, autocommit=True) as connection,
    ):
        connection.execute(ACCOUNTS_DDL)
        run_worker_migrations(dsn, tmp_path)
        yield connection


def test_create_and_find_session(worker_db: psycopg.Connection[tuple[object, ...]]) -> None:
    seed_account(worker_db, user_id="usr_01", email="sinhvien.mau@example.com")
    created = sessions.create_session(worker_db, user_id="usr_01")
    record = sessions.find_active_session(worker_db, created.token)
    assert record is not None
    assert record.user_id == "usr_01"
    assert record.role == "student"
    assert record.session_id == created.session_id
    assert sessions.find_session_by_id(worker_db, created.session_id) is not None


def test_only_token_hash_stored(worker_db: psycopg.Connection[tuple[object, ...]]) -> None:
    seed_account(worker_db, user_id="usr_01", email="sinhvien.mau@example.com")
    created = sessions.create_session(worker_db, user_id="usr_01")
    row = worker_db.execute(
        "SELECT token_hash FROM auth_sessions WHERE session_id = %s",
        (created.session_id,),
    ).fetchone()
    assert row is not None
    assert row[0] != created.token
    assert created.token not in str(row[0])


def test_expired_session_hidden(worker_db: psycopg.Connection[tuple[object, ...]]) -> None:
    seed_account(worker_db, user_id="usr_01", email="sinhvien.mau@example.com")
    created = sessions.create_session(worker_db, user_id="usr_01", ttl=timedelta(seconds=-5))
    assert sessions.find_active_session(worker_db, created.token) is None


def test_revoke_single_and_all(worker_db: psycopg.Connection[tuple[object, ...]]) -> None:
    seed_account(worker_db, user_id="usr_01", email="sinhvien.mau@example.com")
    first = sessions.create_session(worker_db, user_id="usr_01")
    second = sessions.create_session(worker_db, user_id="usr_01")
    assert sessions.revoke_session(worker_db, first.session_id) is True
    assert sessions.revoke_session(worker_db, first.session_id) is False
    assert sessions.find_active_session(worker_db, first.token) is None
    assert sessions.find_active_session(worker_db, second.token) is not None
    assert sessions.revoke_all_sessions(worker_db, "usr_01") == 1
    assert sessions.find_active_session(worker_db, second.token) is None
