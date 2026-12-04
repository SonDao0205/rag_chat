"""Kiểm tra trình chạy migration trên TEST_DATABASE_URL."""

from __future__ import annotations

from pathlib import Path

import psycopg
import pytest

from app.core.migrate import MigrationError, discover_migrations, run_migrations


@pytest.fixture
def migrations_dir(tmp_path: Path) -> Path:
    directory = tmp_path / "migrations"
    directory.mkdir()
    (directory / "0001_tao_bang_mau.sql").write_text(
        "CREATE TABLE mau_p0a (id integer PRIMARY KEY)", encoding="utf-8"
    )
    (directory / "0002_them_cot.sql").write_text(
        "ALTER TABLE mau_p0a ADD COLUMN note text", encoding="utf-8"
    )
    return directory


@pytest.fixture
def clean_database(test_database_url: str):
    def cleanup() -> None:
        with psycopg.connect(test_database_url, autocommit=True) as connection:
            connection.execute("DROP TABLE IF EXISTS mau_p0a")
            connection.execute("DROP TABLE IF EXISTS schema_migrations")

    cleanup()
    yield test_database_url
    cleanup()


def test_discover_orders_by_number(migrations_dir: Path) -> None:
    migrations = discover_migrations(migrations_dir)
    assert [migration.version for migration in migrations] == [1, 2]


def test_discover_rejects_bad_name(tmp_path: Path) -> None:
    (tmp_path / "ten-sai.sql").write_text("SELECT 1", encoding="utf-8")
    with pytest.raises(MigrationError):
        discover_migrations(tmp_path)


def test_apply_and_rerun(clean_database: str, migrations_dir: Path) -> None:
    first = run_migrations(clean_database, migrations_dir)
    assert first == [1, 2]
    second = run_migrations(clean_database, migrations_dir)
    assert second == []
    with psycopg.connect(clean_database) as connection:
        rows = connection.execute(
            "SELECT version, name, checksum FROM schema_migrations ORDER BY version"
        ).fetchall()
    assert [row[0] for row in rows] == [1, 2]
    assert all(row[2] for row in rows)


def test_checksum_change_rejected(clean_database: str, migrations_dir: Path) -> None:
    run_migrations(clean_database, migrations_dir)
    target = migrations_dir / "0001_tao_bang_mau.sql"
    target.write_text("CREATE TABLE mau_p0a (id bigint PRIMARY KEY)", encoding="utf-8")
    with pytest.raises(MigrationError, match="checksum"):
        run_migrations(clean_database, migrations_dir)


def test_failed_migration_rolls_back(clean_database: str, migrations_dir: Path) -> None:
    (migrations_dir / "0003_loi.sql").write_text(
        "CREATE TABLE mau_p0a_loi (id integer);\nSELECT 1/0;", encoding="utf-8"
    )
    with pytest.raises(psycopg.Error):
        run_migrations(clean_database, migrations_dir)
    with psycopg.connect(clean_database) as connection:
        versions = connection.execute(
            "SELECT version FROM schema_migrations ORDER BY version"
        ).fetchall()
        exists = connection.execute("SELECT to_regclass('mau_p0a_loi')").fetchone()
    assert [row[0] for row in versions] == [1, 2]
    assert exists is not None and exists[0] is None
