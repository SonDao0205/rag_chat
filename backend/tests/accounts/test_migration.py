"""Migration 0001_accounts.sql trên schema riêng của P1-A."""

from __future__ import annotations

import psycopg
import pytest

from app.core.migrate import run_migrations
from tests.accounts.conftest import MIGRATIONS_DIR


def table_columns(dsn: str, table: str) -> dict[str, tuple[str, bool]]:
    with psycopg.connect(dsn) as connection:
        rows = connection.execute(
            """
            SELECT column_name, data_type, is_nullable
            FROM information_schema.columns
            WHERE table_schema = current_schema() AND table_name = %s
            """,
            (table,),
        ).fetchall()
    return {str(name): (str(kind), nullable == "YES") for name, kind, nullable in rows}


def test_creates_accounts_table(empty_dsn: str) -> None:
    assert 1 in run_migrations(empty_dsn, MIGRATIONS_DIR)
    columns = table_columns(empty_dsn, "accounts")
    assert set(columns) == {
        "user_id",
        "email",
        "full_name",
        "role",
        "cohort",
        "status",
        "is_change_pass",
        "password_hash",
        "created_at",
        "updated_at",
    }
    assert columns["cohort"][1] is True
    assert columns["status"][1] is False
    assert columns["is_change_pass"][1] is False
    audit_columns = table_columns(empty_dsn, "admin_audit_log")
    assert {"log_id", "actor_user_id", "action", "result", "created_at"} <= set(audit_columns)


def test_rerun_is_idempotent(empty_dsn: str) -> None:
    assert 1 in run_migrations(empty_dsn, MIGRATIONS_DIR)
    assert run_migrations(empty_dsn, MIGRATIONS_DIR) == []


def test_email_unique_and_normalized(empty_dsn: str) -> None:
    run_migrations(empty_dsn, MIGRATIONS_DIR)
    insert = (
        "INSERT INTO accounts (user_id, email, full_name, role, password_hash) "
        "VALUES (%s, %s, %s, %s, %s)"
    )
    with psycopg.connect(empty_dsn, autocommit=True) as connection:
        connection.execute(insert, ("usr_01", "sinhvien.mau@example.com", "Mẫu", "student", "h"))
        with pytest.raises(psycopg.errors.UniqueViolation):
            with connection.transaction():
                connection.execute(
                    insert, ("usr_02", "sinhvien.mau@example.com", "Mẫu 2", "student", "h")
                )
        with pytest.raises(psycopg.errors.CheckViolation):
            with connection.transaction():
                connection.execute(
                    insert, ("usr_03", "SinhVien.Mau@example.com", "Mẫu", "student", "h")
                )
        with pytest.raises(psycopg.errors.CheckViolation):
            with connection.transaction():
                connection.execute(insert, ("usr_04", "x@example.com", "Mẫu", "teacher", "h"))
        with pytest.raises(psycopg.errors.CheckViolation):
            with connection.transaction():
                connection.execute(
                    "UPDATE accounts SET status = 'deleted' WHERE user_id = 'usr_01'"
                )
        with pytest.raises(psycopg.errors.CheckViolation):
            with connection.transaction():
                connection.execute("UPDATE accounts SET full_name = '   ' WHERE user_id = 'usr_01'")
        row = connection.execute(
            "SELECT status, is_change_pass FROM accounts WHERE user_id = 'usr_01'"
        ).fetchone()
    assert row == ("active", False)
