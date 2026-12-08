"""Kiểm tra hai migration của worker 2 chạy được và đúng khóa."""

from __future__ import annotations

from pathlib import Path

import psycopg

from tests.w2_db import ACCOUNTS_DDL, run_worker_migrations, worker_schema


def test_migrations_apply_in_order(test_database_url: str, tmp_path: Path) -> None:
    with (
        worker_schema(test_database_url) as (_schema, dsn),
        psycopg.connect(dsn, autocommit=True) as connection,
    ):
        connection.execute(ACCOUNTS_DDL)
        assert run_worker_migrations(dsn, tmp_path) == [2, 3]
        assert run_worker_migrations(dsn, tmp_path) == []
        columns = connection.execute(
            """
            SELECT table_name, column_name
            FROM information_schema.columns
            WHERE table_schema = current_schema()
              AND table_name IN ('auth_sessions', 'admin_stats_daily')
            ORDER BY table_name, ordinal_position
            """
        ).fetchall()
    by_table: dict[str, list[str]] = {}
    for table, column in columns:
        by_table.setdefault(str(table), []).append(str(column))
    assert by_table["auth_sessions"] == [
        "session_id",
        "user_id",
        "token_hash",
        "created_at",
        "expires_at",
        "revoked_at",
        "user_agent",
    ]
    assert by_table["admin_stats_daily"] == ["stat_date", "metric", "value", "updated_at"]


def test_stats_primary_key(test_database_url: str, tmp_path: Path) -> None:
    with (
        worker_schema(test_database_url) as (_schema, dsn),
        psycopg.connect(dsn, autocommit=True) as connection,
    ):
        connection.execute(ACCOUNTS_DDL)
        run_worker_migrations(dsn, tmp_path)
        primary_keys = connection.execute(
            """
            SELECT tc.constraint_name, kcu.column_name
            FROM information_schema.table_constraints AS tc
            JOIN information_schema.key_column_usage AS kcu
              ON kcu.constraint_name = tc.constraint_name
             AND kcu.table_schema = tc.table_schema
            WHERE tc.table_schema = current_schema()
              AND tc.table_name = 'admin_stats_daily'
              AND tc.constraint_type = 'PRIMARY KEY'
            ORDER BY kcu.ordinal_position
            """
        ).fetchall()
    assert [str(row[1]) for row in primary_keys] == ["stat_date", "metric"]


def test_session_user_id_is_text_foreign_key(test_database_url: str, tmp_path: Path) -> None:
    with (
        worker_schema(test_database_url) as (schema, dsn),
        psycopg.connect(dsn, autocommit=True) as connection,
    ):
        connection.execute(ACCOUNTS_DDL)
        run_worker_migrations(dsn, tmp_path)
        data_type = connection.execute(
            """
            SELECT data_type
            FROM information_schema.columns
            WHERE table_schema = current_schema()
              AND table_name = 'auth_sessions'
              AND column_name = 'user_id'
            """
        ).fetchone()
        foreign_keys = connection.execute(
            """
            SELECT kcu.table_name, ccu.table_name, ccu.column_name
            FROM information_schema.table_constraints AS tc
            JOIN information_schema.key_column_usage AS kcu
              ON kcu.constraint_name = tc.constraint_name
             AND kcu.constraint_schema = tc.constraint_schema
            JOIN information_schema.constraint_column_usage AS ccu
              ON ccu.constraint_name = tc.constraint_name
             AND ccu.constraint_schema = tc.constraint_schema
            WHERE tc.constraint_type = 'FOREIGN KEY'
              AND tc.table_schema = %s
              AND tc.table_name = 'auth_sessions'
            """,
            (schema,),
        ).fetchall()
    assert data_type is not None and data_type[0] == "text"
    assert [tuple(str(item) for item in row) for row in foreign_keys] == [
        ("auth_sessions", "accounts", "user_id")
    ]
