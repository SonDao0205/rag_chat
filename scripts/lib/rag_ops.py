#!/usr/bin/env python3
"""Công cụ phụ cho backup.sh, restore.sh và verify_restore.py (chỉ dùng thư viện chuẩn).

Các lệnh con:
  shell-env    in các gán biến shell (đã quote) của DSN và thư mục từ một tệp .env
  mask         đọc stdin, che mật khẩu trong DSN rồi in ra
  exec         chạy lệnh với môi trường lấy từ tệp .env (không để biến của máy đè lên)
  guard        từ chối khi đích phục hồi trùng môi trường đang phục vụ hoặc thư mục sao lưu
  manifest-build / manifest-verify   lập và kiểm MANIFEST.json
  chroma-info  đọc embedder và số vector của ChromaDB (sqlite, chỉ đọc)
  is-empty-dir kiểm thư mục rỗng; wipe-dir xóa nội dung thư mục có kiểm an toàn

Mã thoát: 0 đạt, 1 lỗi chung, 3 sao lưu không hợp lệ, 4 đích bị từ chối.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import socket
import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
MANIFEST_NAME = "MANIFEST.json"
DUMP_NAME = "db.dump"
DATA_DIRS = ("uploads", "temp", "chroma")
DIR_ENV = {"uploads": "UPLOADS_DIR", "temp": "TEMP_DIR", "chroma": "CHROMA_PATH"}
DEFAULT_DIRS = {"UPLOADS_DIR": ".var/uploads", "TEMP_DIR": ".var/tmp", "CHROMA_PATH": ".var/chroma"}
STAT_KEYS = (
    "migration_version",
    "documents",
    "versions",
    "published_versions",
    "chunks",
    "published_chunks",
    "accounts",
)
LOCAL_HOSTS = {"", "localhost", "127.0.0.1", "::1"}
_DSN_PASSWORD = re.compile(r"(://[^:/@\s]+):[^@\s]*@")
_DB_NAME = re.compile(r"^[A-Za-z0-9_]{1,63}$")
EXIT_BAD_BACKUP = 3
EXIT_REFUSED = 4


class OpsError(Exception):
    def __init__(self, message: str, code: int = 1) -> None:
        super().__init__(message)
        self.code = code


def mask_dsn(text: str) -> str:
    """Che mật khẩu trong mọi DSN có dạng scheme://user:mật-khẩu@host."""
    return _DSN_PASSWORD.sub(r"\1:***@", text)


def parse_env_file(path: Path) -> dict[str, str]:
    """Đọc KEY=VALUE; bỏ dòng trống, dòng chú thích, tiền tố export; cắt ' #' ở giá trị trần."""
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line.removeprefix("export ").lstrip()
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        else:
            value = re.split(r"\s+#", value, maxsplit=1)[0].strip()
        values[key] = value
    return values


def load_env(env_file: Path | None, *, use_process_env: bool) -> dict[str, str]:
    """Gộp tệp .env với môi trường tiến trình. Biến tiến trình thắng, giống pydantic-settings."""
    values: dict[str, str] = {}
    if env_file is not None:
        if not env_file.is_file():
            raise OpsError(f"Không thấy tệp môi trường: {env_file}")
        values.update(parse_env_file(env_file))
    if use_process_env:
        for key in ("DATABASE_URL", *DEFAULT_DIRS):
            if key in os.environ:
                values[key] = os.environ[key]
    return values


def resolve_dir(value: str | None, key: str) -> Path:
    """Đường dẫn tương đối tính từ backend/, đúng như app.core.config."""
    path = Path(value if value else DEFAULT_DIRS[key])
    return Path(os.path.abspath(path if path.is_absolute() else BACKEND_DIR / path))


class Dsn:
    """DSN PostgreSQL đã tách. Mật khẩu chỉ đi ra qua biến môi trường PG*, không qua tham số."""

    def __init__(self, url: str) -> None:
        if not url.startswith(("postgresql://", "postgres://")):
            raise OpsError("DATABASE_URL phải là DSN PostgreSQL.")
        parts = urlsplit(url)
        self.host = parts.hostname or ""
        self.port = parts.port or 5432
        self.user = unquote(parts.username) if parts.username else ""
        self.password = unquote(parts.password) if parts.password else ""
        self.name = unquote(parts.path.lstrip("/"))
        self.options = dict(parse_qsl(parts.query))
        if not self.name:
            raise OpsError("DATABASE_URL thiếu tên database.")

    def masked(self) -> str:
        auth = f"{self.user}:***@" if self.password else (f"{self.user}@" if self.user else "")
        host = self.host or "localhost"
        return f"postgresql://{auth}{host}:{self.port}/{self.name}"

    def pg_env(self, dbname: str | None = None) -> dict[str, str]:
        env = {"PGPORT": str(self.port), "PGDATABASE": dbname or self.name}
        if self.host:
            env["PGHOST"] = self.host
        if self.user:
            env["PGUSER"] = self.user
        if self.password:
            env["PGPASSWORD"] = self.password
        if "sslmode" in self.options:
            env["PGSSLMODE"] = self.options["sslmode"]
        return env

    def same_server_db(self, other: Dsn) -> bool:
        def host(value: str) -> str:
            return "localhost" if value in LOCAL_HOSTS else value.lower()

        return (host(self.host), self.port, self.name) == (host(other.host), other.port, other.name)


def settings_from(env: dict[str, str]) -> tuple[Dsn, dict[str, Path]]:
    if not env.get("DATABASE_URL"):
        raise OpsError("Thiếu DATABASE_URL trong tệp môi trường.")
    dirs = {name: resolve_dir(env.get(key), key) for name, key in DIR_ENV.items()}
    return Dsn(env["DATABASE_URL"]), dirs


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def hash_tree(root: Path, prefix: str) -> dict[str, dict[str, object]]:
    """Băm từng tệp dưới root. Khóa là đường dẫn tương đối kèm prefix, dùng dấu /."""
    result: dict[str, dict[str, object]] = {}
    if not root.is_dir():
        return result
    for path in sorted(root.rglob("*")):
        if path.is_file() and not path.is_symlink():
            key = f"{prefix}/{path.relative_to(root).as_posix()}"
            result[key] = {"sha256": sha256_file(path), "size": path.stat().st_size}
    return result


def chroma_info(chroma_dir: Path) -> dict[str, object]:
    """Embedder và số vector của collection `chunks`, đọc sqlite ở chế độ chỉ đọc."""
    db_file = chroma_dir / "chroma.sqlite3"
    info: dict[str, object] = {"present": False, "embedder": None, "vectors": 0, "ids": []}
    if not db_file.is_file():
        return info
    uri = f"file:{db_file}?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    try:
        row = connection.execute("SELECT id FROM collections WHERE name = 'chunks'").fetchone()
        if row is None:
            return info
        collection_id = row[0]
        meta = connection.execute(
            "SELECT str_value FROM collection_metadata "
            "WHERE collection_id = ? AND key = 'embedder'",
            (collection_id,),
        ).fetchone()
        ids = [
            r[0]
            for r in connection.execute(
                "SELECT e.embedding_id FROM embeddings e JOIN segments s ON s.id = e.segment_id "
                "WHERE s.collection = ? AND s.scope = 'METADATA'",
                (collection_id,),
            )
        ]
    finally:
        connection.close()
    info.update(present=True, embedder=meta[0] if meta else None, vectors=len(ids), ids=ids)
    return info


def read_manifest(backup_dir: Path) -> dict[str, object]:
    path = backup_dir / MANIFEST_NAME
    if not path.is_file():
        raise OpsError(f"Thư mục sao lưu thiếu {MANIFEST_NAME}: {backup_dir}", EXIT_BAD_BACKUP)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise OpsError(f"{MANIFEST_NAME} không phải JSON hợp lệ.", EXIT_BAD_BACKUP) from error
    if not isinstance(data, dict) or data.get("format") != 1:
        raise OpsError(f"{MANIFEST_NAME} sai định dạng.", EXIT_BAD_BACKUP)
    return data


def build_manifest(backup_dir: Path, db_name: str, stats_line: str, stopped_seconds: int) -> dict:
    fields = stats_line.strip().split("|")
    if len(fields) != len(STAT_KEYS) or not all(f.strip().isdigit() for f in fields):
        raise OpsError(f"Kết quả thống kê DB không hợp lệ: {stats_line!r}")
    stats = {key: int(value) for key, value in zip(STAT_KEYS, fields, strict=True)}
    files: dict[str, dict[str, object]] = {}
    dump = backup_dir / DUMP_NAME
    if not dump.is_file():
        raise OpsError(f"Thiếu {DUMP_NAME} trong thư mục sao lưu.")
    files[DUMP_NAME] = {"sha256": sha256_file(dump), "size": dump.stat().st_size}
    for name in DATA_DIRS:
        files.update(hash_tree(backup_dir / name, name))
    chroma = chroma_info(backup_dir / "chroma")
    chroma.pop("ids")
    return {
        "format": 1,
        "created_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_host": socket.gethostname(),
        "database": db_name,
        "db_stats": stats,
        "chroma": chroma,
        "stopped_seconds": stopped_seconds,
        "files": files,
    }


def verify_manifest(backup_dir: Path) -> list[str]:
    """Trả danh sách lỗi: tệp thiếu, sai băm, hoặc tệp thừa không có trong manifest."""
    manifest = read_manifest(backup_dir)
    expected = manifest["files"]
    assert isinstance(expected, dict)
    problems: list[str] = []
    actual: set[str] = set()
    for name in (DUMP_NAME, *DATA_DIRS):
        target = backup_dir / name
        if target.is_file():
            actual.add(name)
        else:
            actual.update(hash_tree(target, name))
    for name, meta in expected.items():
        path = backup_dir / name
        if not path.is_file():
            problems.append(f"thiếu tệp {name}")
        elif sha256_file(path) != meta["sha256"]:
            problems.append(f"sai băm sha256 của {name}")
    problems.extend(f"tệp thừa ngoài manifest: {name}" for name in sorted(actual - set(expected)))
    return problems


def check_target(
    serving: dict[str, str], target: dict[str, str], backup_dir: Path, repo_root: Path
) -> list[str]:
    """Lý do phải từ chối đích phục hồi. Rỗng nghĩa là đích không đụng môi trường đang chạy."""
    reasons: list[str] = []
    s_dirs = {name: resolve_dir(serving.get(key), key) for name, key in DIR_ENV.items()}
    t_dsn, t_dirs = settings_from(target)
    if not _DB_NAME.match(t_dsn.name):
        reasons.append("tên database đích chỉ được gồm chữ, số và dấu gạch dưới (tối đa 63 ký tự)")
    if serving.get("DATABASE_URL") and t_dsn.same_server_db(Dsn(serving["DATABASE_URL"])):
        reasons.append(f"database đích trùng database đang phục vụ ({t_dsn.name})")
    home = Path.home().resolve()
    backup = backup_dir.resolve()
    for name, t_path in t_dirs.items():
        resolved = t_path.resolve()
        if resolved in {Path("/"), home, repo_root.resolve(), BACKEND_DIR.resolve()}:
            reasons.append(f"thư mục đích {name} là thư mục hệ thống hoặc gốc dự án: {t_path}")
        for label, other in (
            *((f"serving {k}", v) for k, v in s_dirs.items()),
            ("sao lưu", backup),
        ):
            other_r = other.resolve()
            if (
                resolved == other_r
                or resolved.is_relative_to(other_r)
                or other_r.is_relative_to(resolved)
            ):
                reasons.append(f"thư mục đích {name} ({t_path}) trùng hoặc lồng với {label}")
    seen = list(t_dirs.items())
    for i, (name, path) in enumerate(seen):
        for other_name, other in seen[i + 1 :]:
            a, b = path.resolve(), other.resolve()
            if a == b or a.is_relative_to(b) or b.is_relative_to(a):
                reasons.append(f"thư mục đích {name} và {other_name} trùng hoặc lồng nhau")
    return reasons


def wipe_dir(path: Path) -> None:
    """Xóa nội dung (giữ thư mục). Từ chối đường dẫn quá nông, thư mục nhà hoặc gốc repo."""
    resolved = path.resolve()
    if len(resolved.parts) < 4 or resolved in {Path.home().resolve(), REPO_ROOT.resolve()}:
        raise OpsError(f"Từ chối xóa thư mục quá nông hoặc nhạy cảm: {path}", EXIT_REFUSED)
    if not resolved.is_dir():
        return
    for child in resolved.iterdir():
        if child.is_dir() and not child.is_symlink():
            shutil.rmtree(child)
        else:
            child.unlink()


def cmd_shell_env(args: argparse.Namespace) -> int:
    env_file = Path(args.env_file) if args.env_file else None
    env = load_env(env_file, use_process_env=not args.target)
    dsn, dirs = settings_from(env)
    pairs = {
        "CFG_DB_HOST": dsn.host,
        "CFG_DB_PORT": str(dsn.port),
        "CFG_DB_USER": dsn.user,
        "CFG_DB_PASSWORD": dsn.password,
        "CFG_DB_NAME": dsn.name,
        "CFG_DB_SSLMODE": dsn.options.get("sslmode", ""),
        "CFG_DB_MASKED": dsn.masked(),
        "CFG_UPLOADS_DIR": str(dirs["uploads"]),
        "CFG_TEMP_DIR": str(dirs["temp"]),
        "CFG_CHROMA_DIR": str(dirs["chroma"]),
    }
    for key, value in pairs.items():
        print(f"{key}={shlex.quote(value)}")
    return 0


def cmd_mask(_: argparse.Namespace) -> int:
    for line in sys.stdin:
        sys.stdout.write(mask_dsn(line))
    return 0


def cmd_exec(args: argparse.Namespace) -> int:
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        raise OpsError("Thiếu lệnh sau --.")
    env_values = parse_env_file(Path(args.env_file))
    environ = {k: v for k, v in os.environ.items() if k not in {"DATABASE_URL", *DEFAULT_DIRS}}
    environ.update(env_values)
    for key in DEFAULT_DIRS:
        environ[key] = str(resolve_dir(environ.get(key), key))
    environ["PYTHONPATH"] = str(BACKEND_DIR) + os.pathsep + environ.get("PYTHONPATH", "")
    os.chdir(args.cwd or BACKEND_DIR)
    os.execvpe(command[0], command, environ)
    return 1  # pragma: no cover


def cmd_guard(args: argparse.Namespace) -> int:
    serving = load_env(Path(args.serving_env) if args.serving_env else None, use_process_env=True)
    target = load_env(Path(args.target_env), use_process_env=False)
    reasons = check_target(serving, target, Path(args.backup_dir), Path(args.repo_root))
    for reason in reasons:
        print(f"TỪ CHỐI: {reason}", file=sys.stderr)
    return EXIT_REFUSED if reasons else 0


def cmd_manifest_build(args: argparse.Namespace) -> int:
    backup_dir = Path(args.backup_dir)
    manifest = build_manifest(backup_dir, args.db_name, args.db_stats, args.stopped_seconds)
    (backup_dir / MANIFEST_NAME).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    total = len(manifest["files"])
    print(f"Manifest: {total} tệp, schema v{manifest['db_stats']['migration_version']}")
    return 0


def cmd_manifest_verify(args: argparse.Namespace) -> int:
    problems = verify_manifest(Path(args.backup_dir))
    for problem in problems:
        print(f"LỖI: {problem}", file=sys.stderr)
    if problems:
        return EXIT_BAD_BACKUP
    print("Manifest khớp: mọi tệp đúng sha256.")
    return 0


def cmd_chroma_info(args: argparse.Namespace) -> int:
    info = chroma_info(Path(args.path))
    info.pop("ids")
    print(json.dumps(info, ensure_ascii=False))
    return 0


def cmd_is_empty_dir(args: argparse.Namespace) -> int:
    path = Path(args.path)
    return 0 if not path.exists() or (path.is_dir() and not any(path.iterdir())) else 1


def cmd_wipe_dir(args: argparse.Namespace) -> int:
    wipe_dir(Path(args.path))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("shell-env")
    p.add_argument("--env-file")
    p.add_argument("--target", action="store_true", help="bỏ qua biến môi trường của máy")
    p.set_defaults(func=cmd_shell_env)
    sub.add_parser("mask").set_defaults(func=cmd_mask)
    p = sub.add_parser("exec")
    p.add_argument("--env-file", required=True)
    p.add_argument("--cwd")
    p.add_argument("command", nargs=argparse.REMAINDER)
    p.set_defaults(func=cmd_exec)
    p = sub.add_parser("guard")
    p.add_argument("--serving-env")
    p.add_argument("--target-env", required=True)
    p.add_argument("--backup-dir", required=True)
    p.add_argument("--repo-root", default=str(REPO_ROOT))
    p.set_defaults(func=cmd_guard)
    p = sub.add_parser("manifest-build")
    p.add_argument("--backup-dir", required=True)
    p.add_argument("--db-name", required=True)
    p.add_argument("--db-stats", required=True, help="a|b|c... theo STAT_KEYS")
    p.add_argument("--stopped-seconds", type=int, default=0)
    p.set_defaults(func=cmd_manifest_build)
    p = sub.add_parser("manifest-verify")
    p.add_argument("--backup-dir", required=True)
    p.set_defaults(func=cmd_manifest_verify)
    p = sub.add_parser("chroma-info")
    p.add_argument("path")
    p.set_defaults(func=cmd_chroma_info)
    p = sub.add_parser("is-empty-dir")
    p.add_argument("path")
    p.set_defaults(func=cmd_is_empty_dir)
    p = sub.add_parser("wipe-dir")
    p.add_argument("path")
    p.set_defaults(func=cmd_wipe_dir)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except OpsError as error:
        print(f"LỖI: {mask_dsn(str(error))}", file=sys.stderr)
        return error.code


if __name__ == "__main__":
    sys.exit(main())
