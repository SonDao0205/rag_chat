"""Tiện ích dựng schema PostgreSQL riêng cho kiểm thử của worker 2.

Mỗi lần chạy tạo một schema tên w2_<chuỗi ngẫu nhiên> trong
TEST_DATABASE_URL rồi đặt search_path cho DSN. Nhờ vậy bảng của worker 1
và dữ liệu dev không bị chạm. Dọn dẹp xóa từng bảng rồi xóa schema, không
dùng CASCADE.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

import psycopg

from app.core.config import BACKEND_DIR
from app.core.migrate import run_migrations

SCHEMA_TABLES = ("auth_sessions", "admin_stats_daily", "accounts", "schema_migrations")

ACCOUNTS_DDL = """
CREATE TABLE accounts (
    user_id text PRIMARY KEY,
    email text NOT NULL UNIQUE,
    full_name text NOT NULL,
    role text NOT NULL,
    cohort text,
    status text NOT NULL DEFAULT 'active',
    is_change_pass boolean NOT NULL DEFAULT true,
    password_hash text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
)
"""


def with_search_path(database_url: str, schema: str) -> str:
    """Gắn options search_path vào DSN để pool và psycopg dùng schema riêng."""
    separator = "&" if "?" in database_url else "?"
    return f"{database_url}{separator}options={quote(f'-csearch_path={schema}')}"


@contextmanager
def worker_schema(test_database_url: str) -> Iterator[tuple[str, str]]:
    """Tạo schema riêng và trả cặp (tên schema, DSN có search_path)."""
    schema = f"w2_{uuid4().hex[:12]}"
    with psycopg.connect(test_database_url, autocommit=True) as connection:
        connection.execute(f'CREATE SCHEMA "{schema}"')
    try:
        yield schema, with_search_path(test_database_url, schema)
    finally:
        with psycopg.connect(test_database_url, autocommit=True) as connection:
            for table in SCHEMA_TABLES:
                connection.execute(f'DROP TABLE IF EXISTS "{schema}"."{table}"')
            connection.execute(f'DROP SCHEMA IF EXISTS "{schema}"')


def seed_account(
    connection: psycopg.Connection[tuple[object, ...]],
    *,
    user_id: str,
    email: str,
    role: str = "student",
    status: str = "active",
    is_change_pass: bool = True,
    cohort: str | None = "K2022",
    password_hash: str = "hash-mau",
) -> None:
    """Chèn một tài khoản giả lập vào schema kiểm thử."""
    connection.execute(
        """
        INSERT INTO accounts
            (user_id, email, full_name, role, cohort, status, is_change_pass, password_hash)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            user_id,
            email,
            "Người Dùng Mẫu",
            role,
            cohort,
            status,
            is_change_pass,
            password_hash,
        ),
    )


def run_worker_migrations(database_url: str, tmp_path: Path) -> list[int]:
    """Áp dụng riêng hai migration của worker 2, không phụ thuộc 0001 của P1-A."""
    directory = tmp_path / "w2_migrations"
    directory.mkdir(exist_ok=True)
    for name in ("0002_auth_sessions.sql", "0003_admin_stats_daily.sql"):
        source = BACKEND_DIR / "migrations" / name
        (directory / name).write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    return run_migrations(database_url, directory)
