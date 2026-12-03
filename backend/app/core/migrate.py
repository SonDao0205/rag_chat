"""Trình chạy migration SQL tự viết, không dùng Alembic.

Tệp migration đặt trong backend/migrations theo mẫu NNNN_ten.sql, chạy
theo thứ tự số. Mỗi tệp chạy trong một transaction riêng và ghi vào bảng
schema_migrations (version, name, checksum, applied_at). Chạy lại không
áp dụng trùng. Tệp đã áp dụng bị đổi nội dung sẽ báo lỗi checksum.

Chạy từ thư mục backend:

    python -m app.core.migrate [--database-url DSN] [--migrations-dir DIR]

Mặc định đọc DATABASE_URL từ môi trường hoặc backend/.env.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import psycopg

from app.core.config import BACKEND_DIR, ConfigError, load_settings

MIGRATIONS_DIR = BACKEND_DIR / "migrations"
MIGRATION_FILENAME = re.compile(r"^(\d{4})_[a-z0-9_]+\.sql$")

CREATE_SCHEMA_MIGRATIONS = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version integer PRIMARY KEY,
    name text NOT NULL,
    checksum text NOT NULL,
    applied_at timestamptz NOT NULL DEFAULT now()
)
"""


class MigrationError(Exception):
    """Tệp migration sai định dạng, trùng số hoặc đổi nội dung sau khi áp dụng."""


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    sql: str
    checksum: str


def discover_migrations(directory: Path) -> list[Migration]:
    if not directory.is_dir():
        raise MigrationError(f"Không tìm thấy thư mục migration: {directory}")
    migrations: list[Migration] = []
    seen: set[int] = set()
    for path in sorted(directory.iterdir()):
        if not path.is_file() or path.suffix != ".sql":
            continue
        matched = MIGRATION_FILENAME.match(path.name)
        if matched is None:
            raise MigrationError(f"Tên tệp migration sai định dạng NNNN_ten.sql: {path.name}")
        version = int(matched.group(1))
        if version in seen:
            raise MigrationError(f"Trùng số migration {version:04d}")
        seen.add(version)
        sql = path.read_text(encoding="utf-8")
        checksum = hashlib.sha256(sql.encode("utf-8")).hexdigest()
        migrations.append(Migration(version, path.name, sql, checksum))
    return migrations


def run_migrations(database_url: str, migrations_dir: Path = MIGRATIONS_DIR) -> list[int]:
    """Áp dụng các migration chưa có, trả về danh sách version vừa áp dụng."""
    migrations = discover_migrations(migrations_dir)
    applied_now: list[int] = []
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute(CREATE_SCHEMA_MIGRATIONS)
        for migration in migrations:
            with connection.transaction():
                row = connection.execute(
                    "SELECT checksum FROM schema_migrations WHERE version = %s",
                    (migration.version,),
                ).fetchone()
                if row is not None:
                    if row[0] != migration.checksum:
                        raise MigrationError(
                            f"Migration {migration.name} đã áp dụng nhưng nội dung tệp "
                            "đã thay đổi (checksum khác). Không tự áp dụng lại."
                        )
                    continue
                connection.execute(migration.sql)
                connection.execute(
                    "INSERT INTO schema_migrations (version, name, checksum) VALUES (%s, %s, %s)",
                    (migration.version, migration.name, migration.checksum),
                )
                applied_now.append(migration.version)
    return applied_now


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Áp dụng migration SQL cho PostgreSQL.")
    parser.add_argument(
        "--database-url",
        default=None,
        help="PostgreSQL DSN. Mặc định đọc DATABASE_URL từ môi trường hoặc backend/.env.",
    )
    parser.add_argument(
        "--migrations-dir",
        type=Path,
        default=MIGRATIONS_DIR,
        help="Thư mục chứa tệp NNNN_ten.sql. Mặc định backend/migrations.",
    )
    args = parser.parse_args(argv)
    try:
        database_url = args.database_url or load_settings().database_url
        applied = run_migrations(database_url, args.migrations_dir)
    except (ConfigError, MigrationError, psycopg.Error) as exc:
        print(f"Lỗi migration: {exc}", file=sys.stderr)
        return 1
    if applied:
        versions = ", ".join(f"{version:04d}" for version in applied)
        print(f"Đã áp dụng migration: {versions}")
    else:
        print("Không có migration mới.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
