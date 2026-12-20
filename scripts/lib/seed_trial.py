#!/usr/bin/env python3
"""Nạp dữ liệu mẫu vào một môi trường DIỄN TẬP để thử sao lưu/phục hồi (không dùng cho vận hành).

Hai bước, đều đọc DATABASE_URL từ môi trường (chạy qua `rag_ops.py exec --env-file ...`):
  prepare  migrate schema và tạo admin đầu tiên (mật khẩu truyền bằng APP_BOOTSTRAP_PASSWORD)
  load     với backend đang chạy ở --base-url: đổi mật khẩu admin, tạo nhóm tài liệu, nạp hai
           tài liệu mẫu từ fixtures/documents, chờ nạp xong, rồi tạo sinh viên K2022 và giảng viên
Mật khẩu admin lấy từ biến SEED_ADMIN_PASSWORD (không in ra, không nằm trong tham số dòng lệnh).
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))

import psycopg  # noqa: E402

FIXTURES = REPO_ROOT / "fixtures" / "documents"
ADMIN_EMAIL = "admin.dien-tap@example.com"
SAMPLES = ("quy-che-dao-tao-mau-2026.1.txt", "quy-trinh-cham-diem-giang-vien-mau.txt")
JOB_WAIT_SECONDS = 120


def call(
    base: str,
    method: str,
    path: str,
    *,
    body: object = None,
    headers: dict[str, str] | None = None,
    raw: bytes | None = None,
) -> tuple[int, dict[str, str], bytes]:
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    hdrs = {"Content-Type": "application/json"} if body is not None else {}
    hdrs.update(headers or {})
    request = urllib.request.Request(base + path, data=data, method=method, headers=hdrs)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), error.read()


def login(base: str, email: str, password: str) -> str:
    status, _, body = call(base, "POST", "/auth/login", body={"email": email, "password": password})
    if status != 200:
        raise SystemExit(f"đăng nhập {email} lỗi HTTP {status}")
    return json.loads(body)["access_token"]


def multipart(fields: dict[str, str], filename: str, content: bytes) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    parts = []
    for key, value in fields.items():
        parts.append(
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'
            ).encode()
        )
    parts.append(
        (
            f'--{boundary}\r\nContent-Disposition: form-data; name="file";'
            f' filename="{filename}"\r\n'
            "Content-Type: text/plain\r\n\r\n"
        ).encode()
        + content
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def prepare() -> None:
    backend = REPO_ROOT / "backend"
    password = os.environ["SEED_ADMIN_PASSWORD"]
    env = {**os.environ, "APP_BOOTSTRAP_PASSWORD": password, "PYTHONPATH": str(backend)}
    for command in (
        [sys.executable, "-m", "app.core.migrate"],
        [
            sys.executable,
            "-m",
            "app.accounts.bootstrap",
            "--email",
            ADMIN_EMAIL,
            "--full-name",
            "Admin diễn tập",
        ],
    ):
        subprocess.run(command, cwd=backend, env=env, check=True, stdout=subprocess.DEVNULL)
    print("prepare: đã migrate và tạo admin diễn tập")


def load(base: str) -> None:
    from app.accounts.passwords import BcryptPasswordHasher

    old = os.environ["SEED_ADMIN_PASSWORD"]
    new = "Moi-" + secrets.token_urlsafe(10)
    token = login(base, ADMIN_EMAIL, old)
    status, _, _ = call(
        base,
        "POST",
        "/auth/password/change",
        body={"current_password": old, "new_password": new},
        headers={"Authorization": f"Bearer {token}"},
    )
    if status != 204:
        raise SystemExit(f"đổi mật khẩu admin lỗi HTTP {status}")
    auth = {"Authorization": f"Bearer {login(base, ADMIN_EMAIL, new)}"}
    status, _, body = call(
        base,
        "POST",
        "/document-groups",
        body={"name": "Diễn tập", "context_enabled": True},
        headers=auth,
    )
    if status != 201:
        raise SystemExit(f"tạo nhóm lỗi HTTP {status}: {body[:200]!r}")
    group_id = json.loads(body)["group_id"]
    catalog = {
        d["file"].split("/")[-1]: d
        for d in json.loads((FIXTURES / "catalog.json").read_text())["documents"]
    }
    jobs = []
    for name in SAMPLES:
        meta = catalog[name]
        fields = {
            "doc_id": meta["doc_id"],
            "version": meta["version"],
            "title": meta["title"],
            "issuer": meta["issuer"],
            "group_id": group_id,
            "access_role": meta["access_role"],
            "context_enabled": "true",
            "cohorts": json.dumps(meta["cohorts"]),
            "effective_date": meta["effective_date"],
            "source_note": "Dữ liệu diễn tập",
        }
        if meta["expires_on"]:
            fields["expires_on"] = meta["expires_on"]
        payload, ctype = multipart(fields, name, (FIXTURES / "files" / name).read_bytes())
        status, _, body = call(
            base, "POST", "/documents", raw=payload, headers={**auth, "Content-Type": ctype}
        )
        if status != 202:
            raise SystemExit(f"nạp {name} lỗi HTTP {status}: {body[:200]!r}")
        jobs.append(json.loads(body)["job_id"])
    deadline = time.monotonic() + JOB_WAIT_SECONDS
    for job in jobs:
        while True:
            status, _, body = call(base, "GET", f"/documents/jobs/{job}", headers=auth)
            state = json.loads(body).get("status") if status == 200 else None
            if state == "ready":
                break
            if state in {"failed", "rejected"} or time.monotonic() > deadline:
                raise SystemExit(f"tác vụ nạp {job} kết thúc ở trạng thái {state}: {body[:200]!r}")
            time.sleep(1)
    hasher = BcryptPasswordHasher(rounds=4)
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as connection:
        for user_id, role, cohort in (
            ("sv_dien_tap", "student", "K2022"),
            ("gv_dien_tap", "lecturer", None),
        ):
            connection.execute(
                "INSERT INTO accounts (user_id, email, full_name, role, cohort, status, "
                "is_change_pass, password_hash) VALUES (%s, %s, %s, %s, %s, 'active', true, %s)",
                (
                    user_id,
                    f"{user_id}@example.com",
                    f"Tài khoản diễn tập {role}",
                    role,
                    cohort,
                    hasher.hash("Dien-tap-" + secrets.token_urlsafe(8)),
                ),
            )
    print(f"load: đã nạp {len(jobs)} tài liệu và tạo 2 tài khoản diễn tập")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("prepare", "load"))
    parser.add_argument("--base-url", default="http://127.0.0.1:18080")
    args = parser.parse_args()
    if args.step == "prepare":
        prepare()
    else:
        load(args.base_url.rstrip("/"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
