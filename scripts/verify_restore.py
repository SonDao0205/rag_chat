#!/usr/bin/env python3
"""Kiểm tra môi trường vừa phục hồi so với bản sao lưu. In OK/FAIL/SKIP từng mục.

Hai pha, vì ChromaDB nhúng trong backend và không được mở cùng một thư mục từ hai tiến trình:
  --phase offline  trước khi chạy backend: sha256 theo manifest, số bản ghi PostgreSQL, vector
                   ChromaDB (embedder và đủ chunk của bản đã công bố)
  --phase online   sau khi backend chạy ở --base-url: /health, BM25 dựng lại, hỏi đáp có trích
                   dẫn, quyền /uploads/ (sinh viên đọc student, bị 404 với tài liệu lecturer)

Cấu hình (DATABASE_URL, CHROMA_PATH, ...) lấy từ biến môi trường; restore.sh nạp từ .env đích.
Pha online tạo hai tài khoản thăm dò (student, lecturer) trong bản phục hồi với mật khẩu ngẫu nhiên
rồi xóa khi xong, vì mật khẩu thật không có trong bản sao lưu. Chỉ dùng trên môi trường đích.
Mã thoát: 0 không có FAIL (SKIP không tính là FAIL nhưng được in rõ), 1 có FAIL, 2 sai cú pháp.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

import psycopg  # noqa: E402
import rag_ops  # noqa: E402

DEFAULT_QUESTION = "Điều kiện tốt nghiệp khóa 2022 cần bao nhiêu tín chỉ?"
BM25_LOG = re.compile(r"Dựng lại BM25: (\d+) chunk của (\d+) phiên bản")
HEALTH_WAIT_SECONDS = 120

RESULTS: list[tuple[str, str, str]] = []


def record(status: str, name: str, detail: str = "") -> None:
    RESULTS.append((status, name, detail))
    print(f"{status:<4} {name}" + (f" - {detail}" if detail else ""), flush=True)


def check(ok: bool, name: str, detail: str = "") -> bool:
    record("OK" if ok else "FAIL", name, detail)
    return ok


def stats(connection: psycopg.Connection) -> dict[str, int]:
    row = connection.execute(
        """SELECT
        (SELECT COALESCE(MAX(version), 0) FROM schema_migrations),
        (SELECT COUNT(*) FROM documents),
        (SELECT COUNT(*) FROM document_versions),
        (SELECT COUNT(*) FROM document_versions WHERE publish_status = 'published'),
        (SELECT COUNT(*) FROM document_chunks),
        (SELECT COUNT(*) FROM document_chunks c JOIN document_versions v USING (version_id)
           WHERE v.publish_status = 'published'),
        (SELECT COUNT(*) FROM accounts)"""
    ).fetchone()
    assert row is not None
    return dict(zip(rag_ops.STAT_KEYS, (int(v) for v in row), strict=True))


def offline(backup: Path) -> None:
    manifest = rag_ops.read_manifest(backup)
    problems = rag_ops.verify_manifest(backup)
    check(not problems, "Bản sao lưu khớp sha256 theo manifest", "; ".join(problems[:3]))

    env = dict(os.environ)
    dsn, dirs = rag_ops.settings_from(env)
    expected = manifest["db_stats"]
    with psycopg.connect(env["DATABASE_URL"]) as connection:
        actual = stats(connection)
        for key in rag_ops.STAT_KEYS:
            if key == "accounts":
                continue
            check(
                actual[key] == expected[key], f"PostgreSQL {key}", f"{actual[key]}/{expected[key]}"
            )
        check(
            actual["accounts"] == expected["accounts"],
            "PostgreSQL accounts",
            f"{actual['accounts']}/{expected['accounts']}",
        )
        published = {
            row[0]
            for row in connection.execute(
                "SELECT c.chunk_id FROM document_chunks c "
                "JOIN document_versions v USING (version_id)"
                " WHERE v.publish_status = 'published'"
            )
        }
    info = rag_ops.chroma_info(dirs["chroma"])
    want = manifest["chroma"]
    if not published and not info["present"]:
        record("OK", "ChromaDB trống như bản gốc (không có chunk công bố)")
        return
    check(bool(info["present"]), "ChromaDB có collection 'chunks'", str(dirs["chroma"]))
    check(
        info["embedder"] == want["embedder"],
        "Embedder ChromaDB khớp bản gốc",
        f"{info['embedder']} / {want['embedder']}",
    )
    check(
        info["vectors"] == want["vectors"],
        "Số vector ChromaDB khớp bản gốc",
        f"{info['vectors']}/{want['vectors']}",
    )
    missing = published - set(info["ids"])
    if missing:
        record(
            "FAIL",
            "Mọi chunk đã công bố có vector trong ChromaDB",
            f"thiếu {len(missing)}/{len(published)}; dựng lại: RUNBOOK 'Dựng lại ChromaDB'",
        )
    else:
        record("OK", "Mọi chunk đã công bố có vector trong ChromaDB", f"{len(published)} chunk")
    extra = len(set(info["ids"]) - published)
    if extra:
        record(
            "SKIP",
            "Vector thừa trong ChromaDB",
            f"{extra} vector của bản chưa công bố/đã xóa (vô hại)",
        )


class Http:
    def __init__(self, base: str) -> None:
        self.base = base.rstrip("/")

    def call(
        self, method: str, path: str, *, body: object = None, headers: dict[str, str] | None = None
    ) -> tuple[int, bytes, dict[str, str]]:
        data = json.dumps(body).encode() if body is not None else None
        hdrs = {"Content-Type": "application/json"} if data else {}
        hdrs.update(headers or {})
        request = urllib.request.Request(self.base + path, data=data, method=method, headers=hdrs)
        try:
            with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310
                return (
                    response.status,
                    response.read(),
                    {k.lower(): v for k, v in response.headers.items()},
                )
        except urllib.error.HTTPError as error:
            return error.code, error.read(), {k.lower(): v for k, v in error.headers.items()}


def wait_health(http: Http) -> bool:
    deadline = time.monotonic() + HEALTH_WAIT_SECONDS
    while time.monotonic() < deadline:
        try:
            status, body, _ = http.call("GET", "/health")
            if status == 200 and json.loads(body).get("database") == "ok":
                return True
        except (urllib.error.URLError, ConnectionError, OSError, ValueError):
            pass
        time.sleep(1)
    return False


def make_probe(
    connection: psycopg.Connection, role: str, cohort: str | None
) -> tuple[str, str, str]:
    from app.accounts.passwords import BcryptPasswordHasher

    suffix = secrets.token_hex(4)
    user_id = f"probe_{role}_{suffix}"
    email = f"{user_id}@example.com"
    password = "Pw!" + secrets.token_urlsafe(12)
    connection.execute(
        "INSERT INTO accounts (user_id, email, full_name, role, cohort, status, is_change_pass, "
        "password_hash) VALUES (%s, %s, %s, %s, %s, 'active', true, %s)",
        (
            user_id,
            email,
            f"Tài khoản thăm dò {role}",
            role,
            cohort,
            BcryptPasswordHasher(rounds=4).hash(password),
        ),
    )
    return user_id, email, password


def login(http: Http, email: str, password: str) -> tuple[dict[str, str], dict[str, str]]:
    status, body, headers = http.call(
        "POST", "/auth/login", body={"email": email, "password": password}
    )
    if status != 200:
        raise RuntimeError(f"đăng nhập thăm dò lỗi HTTP {status}")
    cookie = headers.get("set-cookie", "").split(";", 1)[0]
    token = json.loads(body)["access_token"]
    return {"Authorization": f"Bearer {token}"}, {"Cookie": cookie}


def online(args: argparse.Namespace) -> None:
    http = Http(args.base_url)
    if not check(wait_health(http), "GET /health ok (database ok)", args.base_url):
        return
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as connection:
        published = connection.execute(
            "SELECT COUNT(*) FROM document_chunks c JOIN document_versions v USING (version_id)"
            " WHERE v.publish_status = 'published'"
        ).fetchone()[0]
        versions = connection.execute(
            "SELECT COUNT(*) FROM document_versions WHERE publish_status = 'published'"
        ).fetchone()[0]
        if args.app_log:
            found = None
            for _ in range(30):
                found = BM25_LOG.search(
                    Path(args.app_log).read_text(encoding="utf-8", errors="replace")
                )
                if found:
                    break
                time.sleep(1)
            if found:
                check(
                    int(found.group(1)) == published and int(found.group(2)) == versions,
                    "BM25 dựng lại đủ chunk công bố",
                    f"{found.group(1)} chunk, {found.group(2)} bản; PG {published}/{versions}",
                )
            else:
                record(
                    "FAIL",
                    "BM25 dựng lại đủ chunk công bố",
                    "không thấy dòng 'Dựng lại BM25' trong log",
                )
        else:
            record(
                "SKIP", "BM25 dựng lại đủ chunk công bố", "không có --app-log; chỉ kiểm qua hỏi đáp"
            )
        rows = connection.execute(
            "SELECT v.file_path, d.access_role, v.file_hash FROM document_versions v "
            "JOIN documents d USING (doc_id) WHERE v.publish_status = 'published' "
            "AND v.file_path IS NOT NULL AND v.effective_date <= CURRENT_DATE "
            "AND (v.expires_on IS NULL OR v.expires_on > CURRENT_DATE) ORDER BY v.file_path"
        ).fetchall()
        probes = [
            make_probe(connection, "student", args.cohort),
            make_probe(connection, "lecturer", None),
        ]
        try:
            run_api_checks(http, args, rows, probes)
        finally:
            ids = [p[0] for p in probes]
            connection.execute("DELETE FROM accounts WHERE user_id = ANY(%s)", (ids,))
            record("OK", "Đã xóa tài khoản thăm dò", ", ".join(ids))


def run_api_checks(http: Http, args: argparse.Namespace, rows: list[tuple], probes: list) -> None:
    student_auth, student_cookie = login(http, probes[0][1], probes[0][2])
    lecturer_auth, lecturer_cookie = login(http, probes[1][1], probes[1][2])
    if args.skip_chat:
        record("SKIP", "Hỏi đáp có trích dẫn", "--skip-chat (máy không có API mô hình)")
    else:
        status, body, _ = http.call(
            "POST",
            "/chat",
            body={"question": args.question, "session_id": None},
            headers=student_auth,
        )
        payload = json.loads(body) if status == 200 else {}
        citations = payload.get("citations") or []
        check(
            status == 200 and payload.get("status") == "answered" and len(citations) > 0,
            "Hỏi đáp trả lời có trích dẫn",
            f"HTTP {status}, status={payload.get('status')}, {len(citations)} trích dẫn",
        )
        if citations:
            first = citations[0]
            url = first.get("file_url") or ""
            if url.startswith("/uploads/"):
                code, _, _ = http.call("GET", url, headers=student_cookie)
                check(code == 200, "Liên kết file_url của trích dẫn mở được", f"{url} -> {code}")
    students = [r for r in rows if r[1] == "student"]
    lecturers = [r for r in rows if r[1] in {"lecturer", "admin"}]
    if students:
        path, _, file_hash = students[0]
        code, content, _ = http.call("GET", f"/uploads/{path}", headers=student_cookie)
        same = f"sha256:{hashlib.sha256(content).hexdigest()}" == file_hash
        check(
            code == 200 and same,
            "Sinh viên đọc được tài liệu student, nội dung đúng hash",
            f"/uploads/{path} -> {code}",
        )
    else:
        record("SKIP", "Sinh viên đọc tài liệu student", "không có tài liệu student đang hiệu lực")
    if lecturers:
        path, role, _ = lecturers[0]
        code, _, _ = http.call("GET", f"/uploads/{path}", headers=student_cookie)
        check(code == 404, f"Sinh viên bị 404 với tài liệu {role}", f"/uploads/{path} -> {code}")
        code, _, _ = http.call("GET", f"/uploads/{path}", headers=lecturer_cookie)
        check(
            code == 200 or role == "admin",
            f"Giảng viên đọc được tài liệu {role}"
            if role == "lecturer"
            else "Tài liệu admin: bỏ qua đọc bằng giảng viên",
            f"-> {code}",
        )
    else:
        record("SKIP", "Sinh viên bị 404 với tài liệu lecturer", "không có tài liệu lecturer")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--backup", required=True)
    parser.add_argument("--phase", choices=("offline", "online"), required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:18081")
    parser.add_argument("--app-log")
    parser.add_argument("--question", default=DEFAULT_QUESTION)
    parser.add_argument("--cohort", default="K2022", help="khóa của sinh viên thăm dò")
    parser.add_argument(
        "--skip-chat", action="store_true", help="bỏ kiểm hỏi đáp khi không có mô hình"
    )
    args = parser.parse_args(argv)
    if "DATABASE_URL" not in os.environ:
        print("Thiếu DATABASE_URL (chạy qua restore.sh hoặc đặt biến môi trường).", file=sys.stderr)
        return 2
    try:
        if args.phase == "offline":
            offline(Path(args.backup))
        else:
            online(args)
    except (rag_ops.OpsError, psycopg.Error, RuntimeError) as error:
        record("FAIL", f"Lỗi khi kiểm ({args.phase})", rag_ops.mask_dsn(str(error)).splitlines()[0])
    failed = [r for r in RESULTS if r[0] == "FAIL"]
    skipped = [r for r in RESULTS if r[0] == "SKIP"]
    print(
        f"Tổng kết pha {args.phase}: {len(RESULTS) - len(failed) - len(skipped)} OK, "
        f"{len(failed)} FAIL, {len(skipped)} SKIP"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
