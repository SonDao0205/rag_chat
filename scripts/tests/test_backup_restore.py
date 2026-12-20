"""Kiểm thử backup.sh, restore.sh và rag_ops.py bằng stub PostgreSQL và dữ liệu giả trong tmp.

Không dừng dịch vụ thật, không gọi mạng. Bản kiểm cuối dùng PostgreSQL thật nếu
TEST_DATABASE_URL truy cập được (schema/database tiền tố p4w4_).
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import sqlite3
import subprocess
from pathlib import Path

import psycopg
import pytest
import rag_ops
from conftest import SCRIPTS, Env

BACKUP = str(SCRIPTS / "backup.sh")
RESTORE = str(SCRIPTS / "restore.sh")


def make_backup(env: Env, tmp_path: Path, *extra: str, stub: dict[str, str] | None = None):
    target = tmp_path / "backups"
    result = env.run(
        BACKUP,
        "--env-file",
        str(env.env_file),
        "--target-dir",
        str(target),
        "--assume-stopped",
        *extra,
        extra=stub,
    )
    return target, result


def only_backup(target: Path, suffix: str = "") -> Path:
    found = sorted(target.glob(f"rag-backup-*{suffix}"))
    found = [p for p in found if suffix or p.suffix not in {".partial", ".failed"}]
    assert len(found) == 1, found
    return found[0]


def write_target_env(path: Path, root: Path, db: str = "rag_restore_x") -> Path:
    path.write_text(
        f"DATABASE_URL=postgresql://rag:pw@dbhost:5439/{db}\n"
        f"UPLOADS_DIR={root}/uploads\nTEMP_DIR={root}/tmp\nCHROMA_PATH={root}/chroma\n"
    )
    return path


# ---- sao lưu -------------------------------------------------------------------------------


def test_backup_manifest_lists_every_component_with_matching_hash(env: Env, tmp_path: Path):
    target, result = make_backup(env, tmp_path)
    assert result.returncode == 0, result.stderr
    backup = only_backup(target)
    manifest = json.loads((backup / "MANIFEST.json").read_text())
    assert set(manifest["files"]) == {
        "db.dump",
        "uploads/ver_a.txt",
        "uploads/ver_b.txt",
        "temp/upload-1.part",
    }
    assert manifest["db_stats"]["published_chunks"] == 10
    assert manifest["db_stats"]["accounts"] == 3
    assert rag_ops.verify_manifest(backup) == []


def test_tampered_file_is_detected_by_manifest(env: Env, tmp_path: Path):
    target, _ = make_backup(env, tmp_path)
    backup = only_backup(target)
    (backup / "uploads" / "ver_a.txt").write_text("bị sửa")
    problems = rag_ops.verify_manifest(backup)
    assert any("ver_a.txt" in p for p in problems)
    (backup / "uploads" / "thua.txt").write_text("thừa")
    assert any("thua.txt" in p for p in rag_ops.verify_manifest(backup))


def test_dry_run_changes_nothing(env: Env, tmp_path: Path):
    target = tmp_path / "backups"
    result = env.run(
        BACKUP,
        "--env-file",
        str(env.env_file),
        "--target-dir",
        str(target),
        "--pid-file",
        str(tmp_path / "no.pid"),
        "--dry-run",
    )
    assert result.returncode == 0, result.stderr
    assert not target.exists()
    assert not env.log.exists(), "dry-run không được gọi pg_dump/psql"
    assert (env.uploads / "ver_a.txt").read_text() == "nội dung A"


def test_failure_midway_restarts_service_and_marks_failed(env: Env, tmp_path: Path):
    marker = tmp_path / "started"
    target = tmp_path / "backups"
    result = env.run(
        BACKUP,
        "--env-file",
        str(env.env_file),
        "--target-dir",
        str(target),
        "--stop-cmd",
        "true",
        "--start-cmd",
        f"touch {marker}",
        extra={"STUB_DUMP_FAIL": "1"},
    )
    assert result.returncode == 1
    assert marker.exists(), "dịch vụ phải được khởi động lại dù pg_dump lỗi"
    assert list(target.glob("*.failed")) and not list(target.glob("*.partial"))
    assert not [p for p in target.iterdir() if p.suffix not in {".failed"}]


def test_password_never_in_output_or_argv(env: Env, tmp_path: Path):
    target, result = make_backup(env, tmp_path)
    assert result.returncode == 0
    assert env.password not in result.stdout + result.stderr
    argv_lines = [ln.split(" | ")[0] for ln in env.log.read_text().splitlines()]
    assert all(env.password not in ln for ln in argv_lines)
    assert "pg_dump" in env.log.read_text()
    assert env.password not in (only_backup(target) / "MANIFEST.json").read_text()
    # mật khẩu chỉ đi qua PGPASSWORD của lệnh con
    assert f"PGPASSWORD={env.password}" in env.log.read_text()


def test_pid_file_flow_sends_sigterm_then_restarts(env: Env, tmp_path: Path):
    # tiến trình mồ côi (cha là init) để kill -0 không thấy zombie của pytest
    spawned = subprocess.run(
        ["sh", "-c", "sleep 300 >/dev/null 2>&1 & echo $!"],
        capture_output=True,
        text=True,
        check=True,
    )
    pid = int(spawned.stdout.strip())
    pid_file = tmp_path / "app.pid"
    pid_file.write_text(str(pid))
    marker = tmp_path / "started"
    try:
        result = env.run(
            BACKUP,
            "--env-file",
            str(env.env_file),
            "--target-dir",
            str(tmp_path / "b"),
            "--pid-file",
            str(pid_file),
            "--start-cmd",
            f"touch {marker}",
        )
        assert result.returncode == 0, result.stderr
        with pytest.raises(ProcessLookupError):
            os.kill(pid, 0)
        assert marker.exists()
    finally:
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, 9)


def test_backup_requires_a_way_to_pause_writes(env: Env, tmp_path: Path):
    result = env.run(BACKUP, "--env-file", str(env.env_file), "--target-dir", str(tmp_path / "b"))
    assert result.returncode == 2


# ---- phục hồi: từ chối đích ---------------------------------------------------------------


def restore_args(env: Env, backup: Path, target_env: Path, db: str, *extra: str) -> list[str]:
    return [
        RESTORE,
        "--backup",
        str(backup),
        "--target-env",
        str(target_env),
        "--serving-env",
        str(env.env_file),
        "--confirm-target",
        db,
        *extra,
    ]


def test_restore_rejects_target_equal_to_serving(env: Env, tmp_path: Path):
    target, _ = make_backup(env, tmp_path)
    before = env.log.read_text()
    result = env.run(*restore_args(env, only_backup(target), env.env_file, "rag_serving"))
    assert result.returncode == 4
    assert "TỪ CHỐI" in result.stdout + result.stderr
    assert env.log.read_text() == before, "từ chối phải xảy ra trước mọi lệnh PostgreSQL"


def test_restore_rejects_target_dir_inside_serving_or_repo(env: Env, tmp_path: Path):
    target, _ = make_backup(env, tmp_path)
    bad = write_target_env(tmp_path / "t.env", env.root)  # thư mục trùng serving, DB khác
    result = env.run(*restore_args(env, only_backup(target), bad, "rag_restore_x"))
    assert result.returncode == 4
    assert "trùng hoặc lồng" in result.stdout + result.stderr


def test_restore_rejects_non_empty_target_dirs(env: Env, tmp_path: Path):
    target, _ = make_backup(env, tmp_path)
    dest = tmp_path / "dest"
    (dest / "uploads").mkdir(parents=True)
    (dest / "uploads" / "dang_dung.txt").write_text("không được ghi đè")
    target_env = write_target_env(tmp_path / "t.env", dest)
    result = env.run(*restore_args(env, only_backup(target), target_env, "rag_restore_x"))
    assert result.returncode == 4
    assert "không rỗng" in result.stdout + result.stderr
    assert (dest / "uploads" / "dang_dung.txt").read_text() == "không được ghi đè"


def test_restore_requires_confirmation_and_dry_run_changes_nothing(env: Env, tmp_path: Path):
    target, _ = make_backup(env, tmp_path)
    before = env.log.read_text()
    dest = tmp_path / "dest"
    target_env = write_target_env(tmp_path / "t.env", dest)
    wrong = env.run(*restore_args(env, only_backup(target), target_env, "ten_khac"))
    assert wrong.returncode == 4
    dry = env.run(*restore_args(env, only_backup(target), target_env, "rag_restore_x", "--dry-run"))
    assert dry.returncode == 0, dry.stderr
    assert not dest.exists()
    added = env.log.read_text()[len(before) :]
    assert "pg_restore" not in added
    assert "CREATE DATABASE" not in added and "DROP" not in added, "chỉ được đọc, không ghi"


def test_restore_refuses_corrupt_backup(env: Env, tmp_path: Path):
    target, _ = make_backup(env, tmp_path)
    backup = only_backup(target)
    (backup / "db.dump").write_text("hỏng")
    target_env = write_target_env(tmp_path / "t.env", tmp_path / "dest")
    result = env.run(*restore_args(env, backup, target_env, "rag_restore_x"))
    assert result.returncode == 3


# ---- rag_ops ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("postgresql://u:hunter2@h:5432/db", "postgresql://u:***@h:5432/db"),
        ("lỗi kết nối postgres://a:b@c/d và postgresql://x:y@z/w", "***@c/d"),
        ("không có mật khẩu postgresql://h/db", "postgresql://h/db"),
    ],
)
def test_mask_dsn(raw: str, expected: str):
    masked = rag_ops.mask_dsn(raw)
    assert expected in masked
    assert "hunter2" not in masked and ":b@" not in masked and ":y@" not in masked


def test_guard_rejects_invalid_database_names(tmp_path: Path):
    serving = {"DATABASE_URL": "postgresql://h/serving"}
    for name in ("bad-name", "a;drop", "x" * 64):
        target = {
            "DATABASE_URL": f"postgresql://h/{name}",
            "UPLOADS_DIR": str(tmp_path / "u"),
            "TEMP_DIR": str(tmp_path / "t"),
            "CHROMA_PATH": str(tmp_path / "c"),
        }
        assert rag_ops.check_target(serving, target, tmp_path / "bk", rag_ops.REPO_ROOT), name


def test_chroma_info_reads_collection_without_chromadb(tmp_path: Path):
    db = tmp_path / "chroma.sqlite3"
    connection = sqlite3.connect(db)
    connection.executescript(
        """
        CREATE TABLE collections (id TEXT, name TEXT);
        CREATE TABLE collection_metadata (collection_id TEXT, key TEXT, str_value TEXT);
        CREATE TABLE segments (id TEXT, type TEXT, scope TEXT, collection TEXT);
        CREATE TABLE embeddings (id INTEGER, segment_id TEXT, embedding_id TEXT);
        INSERT INTO collections VALUES ('c1', 'chunks');
        INSERT INTO collection_metadata VALUES ('c1', 'embedder', 'hashing-256');
        INSERT INTO segments VALUES ('s1', 'sqlite', 'METADATA', 'c1');
        INSERT INTO segments VALUES ('s2', 'hnsw', 'VECTOR', 'c1');
        INSERT INTO embeddings VALUES (1, 's1', 'chunk_a'), (2, 's1', 'chunk_b');
        """
    )
    connection.commit()
    connection.close()
    info = rag_ops.chroma_info(tmp_path)
    assert info["present"] and info["embedder"] == "hashing-256"
    assert sorted(info["ids"]) == ["chunk_a", "chunk_b"] and info["vectors"] == 2


def test_chroma_info_absent_directory(tmp_path: Path):
    assert rag_ops.chroma_info(tmp_path / "khong-co")["present"] is False


# ---- PostgreSQL thật (bỏ qua nếu không truy cập được) ---------------------------------------


def _real_pg():
    url = os.environ.get("TEST_DATABASE_URL", "postgresql://localhost:5432/rag_chat_test")
    if not (shutil.which("pg_dump") and shutil.which("pg_restore")):
        pytest.skip("không có pg_dump/pg_restore")
    try:
        psycopg.connect(url, connect_timeout=3).close()
    except psycopg.Error:
        pytest.skip("TEST_DATABASE_URL không truy cập được")
    return url


def test_real_postgres_backup_then_restore_into_new_database(tmp_path: Path):
    url = _real_pg()
    host_url = url.rsplit("/", 1)[0]
    suffix = os.urandom(3).hex()
    src_db, dst_db = f"p4w4_src_{suffix}", f"p4w4_dst_{suffix}"
    admin = psycopg.connect(f"{host_url}/postgres", autocommit=True)
    try:
        admin.execute(f'CREATE DATABASE "{src_db}"')
        with psycopg.connect(f"{host_url}/{src_db}", autocommit=True) as src:
            src.execute("CREATE TABLE schema_migrations (version int, name text)")
            src.execute("INSERT INTO schema_migrations VALUES (9, 'x')")
            for table in ("documents", "document_versions", "document_chunks", "accounts"):
                col = (
                    "publish_status text, version_id text"
                    if table != "documents"
                    else "doc_id text"
                )
                src.execute(f"CREATE TABLE {table} ({col}, n int DEFAULT 1)")
        serving = tmp_path / "serving"
        for d in ("uploads", "tmp", "chroma"):
            (serving / d).mkdir(parents=True)
        (serving / "uploads" / "f.txt").write_text("x")
        env_file = tmp_path / "src.env"
        env_file.write_text(
            f"DATABASE_URL={host_url}/{src_db}\nUPLOADS_DIR={serving}/uploads\n"
            f"TEMP_DIR={serving}/tmp\nCHROMA_PATH={serving}/chroma\n"
        )
        backup = subprocess.run(
            [
                "zsh",
                BACKUP,
                "--env-file",
                str(env_file),
                "--target-dir",
                str(tmp_path / "bk"),
                "--assume-stopped",
            ],
            capture_output=True,
            text=True,
            env={**os.environ, "PYTHON_BIN": "python3"},
            check=False,
        )
        assert backup.returncode == 0, backup.stdout + backup.stderr
        dump = next((tmp_path / "bk").glob("rag-backup-*/db.dump"))
        admin.execute(f'CREATE DATABASE "{dst_db}"')
        restored = subprocess.run(
            [
                "pg_restore",
                "--no-owner",
                "--no-acl",
                "--exit-on-error",
                "-d",
                f"{host_url}/{dst_db}",
                str(dump),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert restored.returncode == 0, restored.stderr
        with psycopg.connect(f"{host_url}/{dst_db}") as dst:
            assert dst.execute("SELECT version FROM schema_migrations").fetchone() == (9,)
    finally:
        for db in (src_db, dst_db):
            admin.execute(f'DROP DATABASE IF EXISTS "{db}" WITH (FORCE)')
        admin.close()
