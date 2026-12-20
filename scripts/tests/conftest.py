"""Công cụ dùng chung: stub pg_dump/pg_restore/psql và môi trường giả trong thư mục tạm."""

from __future__ import annotations

import os
import stat
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS / "lib"))

STUB_PG_DUMP = """#!/bin/sh
# stub: ghi argv và PGPASSWORD vào log, tạo db.dump giả (hoặc thất bại nếu STUB_DUMP_FAIL=1)
echo "pg_dump $* | PGPASSWORD=${PGPASSWORD:-}" >> "$STUB_LOG"
[ "${STUB_DUMP_FAIL:-0}" = 1 ] && { echo "pg_dump: lỗi giả lập" >&2; exit 1; }
out=""
while [ $# -gt 0 ]; do [ "$1" = "-f" ] && out=$2; shift; done
printf 'DUMP-GIA' > "$out"
"""
STUB_PG_RESTORE = """#!/bin/sh
echo "pg_restore $*" >> "$STUB_LOG"
exit 0
"""
STUB_PSQL = """#!/bin/sh
echo "psql $*" >> "$STUB_LOG"
echo "9|2|2|2|10|10|3"
"""


@dataclass
class Env:
    root: Path
    env_file: Path
    uploads: Path
    temp: Path
    chroma: Path
    log: Path
    bin: dict[str, str]
    password: str = "s3cret-pw-do-not-leak"

    def run(self, *args: str, extra: dict[str, str] | None = None) -> subprocess.CompletedProcess:
        environ = {
            **os.environ,
            "STUB_LOG": str(self.log),
            "PYTHON_BIN": sys.executable,
            "PYTHONDONTWRITEBYTECODE": "1",
            **self.bin,
            **(extra or {}),
        }
        environ.pop("DATABASE_URL", None)
        return subprocess.run(
            ["zsh", *args], capture_output=True, text=True, env=environ, timeout=120, check=False
        )


def _stub(path: Path, body: str) -> str:
    path.write_text(body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


@pytest.fixture
def env(tmp_path: Path) -> Env:
    root = tmp_path / "serving"
    uploads, temp, chroma = root / "uploads", root / "tmp", root / "chroma"
    for directory in (uploads, temp, chroma):
        directory.mkdir(parents=True)
    (uploads / "ver_a.txt").write_text("nội dung A")
    (uploads / "ver_b.txt").write_text("nội dung B")
    (temp / "upload-1.part").write_text("dở")
    env_file = root / "serving.env"
    password = "s3cret-pw-do-not-leak"
    env_file.write_text(
        f"DATABASE_URL=postgresql://rag:{password}@dbhost:5439/rag_serving\n"
        f"UPLOADS_DIR={uploads}\nTEMP_DIR={temp}\nCHROMA_PATH={chroma}\n"
    )
    bindir = tmp_path / "bin"
    bindir.mkdir()
    return Env(
        root=root,
        env_file=env_file,
        uploads=uploads,
        temp=temp,
        chroma=chroma,
        log=tmp_path / "stub.log",
        bin={
            "PG_DUMP_BIN": _stub(bindir / "pg_dump", STUB_PG_DUMP),
            "PG_RESTORE_BIN": _stub(bindir / "pg_restore", STUB_PG_RESTORE),
            "PSQL_BIN": _stub(bindir / "psql", STUB_PSQL),
        },
        password=password,
    )
