"""Kiểm tra /uploads/ theo role, hiệu lực, trạng thái duyệt, phiên và đường dẫn."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient

from app.auth.cookies import SESSION_COOKIE_NAME
from app.auth.sessions import create_session, revoke_session
from app.documents.files.catalog import UploadedFileRecord
from app.documents.files.module import FILES_MODULE
from app.documents.files.paths import normalize_relative_path
from app.main import create_app
from app.stats.vietnam_day import vietnam_today
from tests.conftest import make_settings
from tests.w2_db import ACCOUNTS_DDL, run_worker_migrations, seed_account, worker_schema

NOT_FOUND_MESSAGE = "Tệp không tồn tại hoặc tài khoản không có quyền đọc."
PDF_BYTES = b"%PDF-1.4\n" + bytes(range(256)) * 4
TXT_BYTES = "Nội dung văn bản mẫu.\n".encode()


@dataclass
class FakeCatalog:
    records: dict[str, UploadedFileRecord] = field(default_factory=dict)

    def find_by_path(self, relative_path: str) -> UploadedFileRecord | None:
        return self.records.get(relative_path)


def _record(
    path: str,
    *,
    access_role: str = "student",
    effective_date: date | None = None,
    expires_on: date | None = None,
    approved: bool = True,
) -> UploadedFileRecord:
    today = vietnam_today()
    return UploadedFileRecord(
        relative_path=path,
        access_role=access_role,
        effective_date=effective_date if effective_date is not None else today - timedelta(days=30),
        expires_on=expires_on,
        approved=approved,
    )


@dataclass
class Ctx:
    client: TestClient
    tokens: dict[str, str]
    uploads: Path
    catalog: FakeCatalog


def _write(uploads: Path, relative: str, content: bytes) -> None:
    target = uploads / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)


@pytest.fixture
def ctx(test_database_url: str, tmp_path: Path) -> Iterator[Ctx]:
    today = vietnam_today()
    with (
        worker_schema(test_database_url) as (_schema, dsn),
        psycopg.connect(dsn, autocommit=True) as seed,
    ):
        seed.execute(ACCOUNTS_DDL)
        run_worker_migrations(dsn, tmp_path)
        seed_account(seed, user_id="usr_admin", email="quantri@example.com", role="admin")
        seed_account(seed, user_id="usr_lecturer", email="giangvien@example.com", role="lecturer")
        seed_account(seed, user_id="usr_student", email="sinhvien@example.com")
        seed_account(seed, user_id="usr_temp", email="tam@example.com", is_change_pass=False)
        tokens: dict[str, str] = {}
        sessions = {}
        for name, user_id in (
            ("admin", "usr_admin"),
            ("lecturer", "usr_lecturer"),
            ("student", "usr_student"),
            ("temp", "usr_temp"),
            ("revoked", "usr_student"),
        ):
            created = create_session(seed, user_id=user_id)
            tokens[name] = created.token
            sessions[name] = created.session_id
        revoke_session(seed, sessions["revoked"])

        settings = make_settings(tmp_path, database_url=dsn)
        uploads = settings.uploads_dir
        files = {
            "quy-che-sv.pdf": (PDF_BYTES, _record("quy-che-sv.pdf")),
            "noi-bo.txt": (TXT_BYTES, _record("noi-bo.txt", access_role="lecturer")),
            "quan-tri.pdf": (PDF_BYTES, _record("quan-tri.pdf", access_role="admin")),
            "het-han.pdf": (
                PDF_BYTES,
                _record("het-han.pdf", expires_on=today - timedelta(days=1)),
            ),
            "chua-duyet.pdf": (PDF_BYTES, _record("chua-duyet.pdf", approved=False)),
            "chua-hieu-luc.pdf": (
                PDF_BYTES,
                _record("chua-hieu-luc.pdf", effective_date=today + timedelta(days=1)),
            ),
            "con-han.pdf": (
                PDF_BYTES,
                _record("con-han.pdf", expires_on=today + timedelta(days=1)),
            ),
            "khoa/2026/thu-muc.pdf": (PDF_BYTES, _record("khoa/2026/thu-muc.pdf")),
        }
        catalog = FakeCatalog()
        for relative, (content, record) in files.items():
            _write(uploads, relative, content)
            catalog.records[relative] = record
        # Tệp còn trên đĩa nhưng bản ghi đã xóa vĩnh viễn: catalog không có bản ghi.
        _write(uploads, "da-xoa.pdf", PDF_BYTES)
        # Bản ghi còn nhưng tệp đã mất trên đĩa.
        catalog.records["mat-tep.pdf"] = _record("mat-tep.pdf")

        app = create_app(settings)
        assert FILES_MODULE.router is not None
        app.include_router(FILES_MODULE.router)
        app.state.uploaded_file_catalog = catalog
        with TestClient(app) as client:
            yield Ctx(client=client, tokens=tokens, uploads=uploads, catalog=catalog)


def _headers(ctx: Ctx, who: str | None, extra: dict[str, str] | None) -> dict[str, str]:
    headers = dict(extra or {})
    if who is not None:
        headers["Cookie"] = f"{SESSION_COOKIE_NAME}={ctx.tokens[who]}"
    return headers


def _get(
    ctx: Ctx, path: str, who: str | None = "student", headers: dict[str, str] | None = None
) -> httpx.Response:
    return ctx.client.get(path, headers=_headers(ctx, who, headers))


def _assert_not_found(response: httpx.Response) -> None:
    assert response.status_code == 404
    body = response.json()
    assert body["code"] == "not_found"
    assert body["message"] == NOT_FOUND_MESSAGE


def test_student_opens_pdf_inline_with_contract_headers(ctx: Ctx) -> None:
    response = _get(ctx, "/uploads/quy-che-sv.pdf")
    assert response.status_code == 200
    headers = response.headers
    assert headers["content-type"] == "application/pdf"
    assert headers["content-disposition"] == "inline"
    assert headers["cache-control"] == "private, no-store"
    assert headers["accept-ranges"] == "bytes"
    assert response.content == PDF_BYTES


def test_lecturer_opens_txt_with_text_media_type(ctx: Ctx) -> None:
    response = _get(ctx, "/uploads/noi-bo.txt", who="lecturer")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert response.content == TXT_BYTES


def test_nested_path_is_served(ctx: Ctx) -> None:
    response = _get(ctx, "/uploads/khoa/2026/thu-muc.pdf")
    assert response.status_code == 200


@pytest.mark.parametrize(
    ("path", "who", "expected"),
    [
        ("/uploads/quy-che-sv.pdf", "admin", 200),
        ("/uploads/quy-che-sv.pdf", "lecturer", 200),
        ("/uploads/noi-bo.txt", "admin", 200),
        ("/uploads/noi-bo.txt", "student", 404),
        ("/uploads/quan-tri.pdf", "admin", 200),
        ("/uploads/quan-tri.pdf", "lecturer", 404),
        ("/uploads/quan-tri.pdf", "student", 404),
    ],
)
def test_role_hierarchy_against_access_role(ctx: Ctx, path: str, who: str, expected: int) -> None:
    response = _get(ctx, path, who=who)
    assert response.status_code == expected
    if expected == 404:
        _assert_not_found(response)


@pytest.mark.parametrize(
    "path",
    [
        "/uploads/het-han.pdf",
        "/uploads/chua-duyet.pdf",
        "/uploads/chua-hieu-luc.pdf",
        "/uploads/da-xoa.pdf",
        "/uploads/mat-tep.pdf",
        "/uploads/khong-co.pdf",
    ],
)
def test_unreadable_documents_return_404_even_for_admin(ctx: Ctx, path: str) -> None:
    _assert_not_found(_get(ctx, path, who="admin"))


def test_document_expiring_tomorrow_is_still_readable(ctx: Ctx) -> None:
    assert _get(ctx, "/uploads/con-han.pdf").status_code == 200


def test_expiry_day_itself_is_not_readable(ctx: Ctx) -> None:
    ctx.catalog.records["con-han.pdf"] = _record("con-han.pdf", expires_on=vietnam_today())
    _assert_not_found(_get(ctx, "/uploads/con-han.pdf"))


def test_missing_session_is_401(ctx: Ctx) -> None:
    response = _get(ctx, "/uploads/quy-che-sv.pdf", who=None)
    assert response.status_code == 401
    assert response.json()["code"] == "unauthenticated"


def test_revoked_session_is_rejected(ctx: Ctx) -> None:
    response = _get(ctx, "/uploads/quy-che-sv.pdf", who="revoked")
    assert response.status_code == 401


def test_temporary_password_account_is_403(ctx: Ctx) -> None:
    response = _get(ctx, "/uploads/quy-che-sv.pdf", who="temp")
    assert response.status_code == 403
    assert response.json()["code"] == "password_change_required"


def test_head_returns_headers_without_body_and_same_authorization(ctx: Ctx) -> None:
    allowed = ctx.client.head("/uploads/quy-che-sv.pdf", headers=_headers(ctx, "student", None))
    assert allowed.status_code == 200
    assert allowed.content == b""
    assert allowed.headers["content-length"] == str(len(PDF_BYTES))
    assert allowed.headers["content-type"] == "application/pdf"
    assert allowed.headers["accept-ranges"] == "bytes"
    denied = ctx.client.head("/uploads/noi-bo.txt", headers=_headers(ctx, "student", None))
    assert denied.status_code == 404
    anonymous = ctx.client.head("/uploads/quy-che-sv.pdf")
    assert anonymous.status_code == 401


def test_range_request_returns_partial_content_when_allowed(ctx: Ctx) -> None:
    response = _get(ctx, "/uploads/quy-che-sv.pdf", headers={"Range": "bytes=0-7"})
    assert response.status_code == 206
    assert response.content == PDF_BYTES[:8]
    assert response.headers["content-range"] == f"bytes 0-7/{len(PDF_BYTES)}"
    assert response.headers["cache-control"] == "private, no-store"


def test_range_request_does_not_bypass_authorization(ctx: Ctx) -> None:
    ranged = {"Range": "bytes=0-7"}
    _assert_not_found(_get(ctx, "/uploads/noi-bo.txt", headers=ranged))
    _assert_not_found(_get(ctx, "/uploads/da-xoa.pdf", who="admin", headers=ranged))
    assert _get(ctx, "/uploads/quy-che-sv.pdf", who=None, headers=ranged).status_code == 401


@pytest.mark.parametrize(
    "path",
    [
        "/uploads/../quy-che-sv.pdf",
        "/uploads/%2e%2e/quy-che-sv.pdf",
        "/uploads/khoa/%2e%2e/%2e%2e/secret.txt",
        "/uploads/%2fetc/passwd",
        "/uploads//etc/passwd",
        "/uploads/khoa%5c..%5csecret.txt",
        "/uploads/quy-che-sv.pdf%00.txt",
    ],
)
def test_path_traversal_returns_404(ctx: Ctx, path: str) -> None:
    (ctx.uploads.parent / "secret.txt").write_text("bí mật", encoding="utf-8")
    response = _get(ctx, path, who="admin")
    assert response.status_code == 404
    assert "bí mật" not in response.text


@pytest.mark.parametrize(
    "raw",
    ["", "/etc/passwd", "a/../b", "./a", "a//b", "a/", "a\\b", "a\x00b", "..", "a/.."],
)
def test_normalize_rejects_unsafe_paths(raw: str) -> None:
    assert normalize_relative_path(raw) is None


def test_normalize_keeps_clean_relative_path() -> None:
    assert normalize_relative_path("khoa/2026/a.pdf") == "khoa/2026/a.pdf"


def test_symlink_escaping_uploads_is_not_served(ctx: Ctx, tmp_path: Path) -> None:
    outside = tmp_path / "ngoai.pdf"
    outside.write_bytes(b"ngoai-thu-muc")
    (ctx.uploads / "lien-ket.pdf").symlink_to(outside)
    ctx.catalog.records["lien-ket.pdf"] = _record("lien-ket.pdf")
    _assert_not_found(_get(ctx, "/uploads/lien-ket.pdf", who="admin"))


def test_symlink_to_other_file_inside_uploads_is_not_served(ctx: Ctx) -> None:
    # Liên kết trỏ sang tệp quyền cao hơn trong cùng thư mục không được dùng để nâng quyền.
    (ctx.uploads / "muon-xem.pdf").symlink_to(ctx.uploads / "quan-tri.pdf")
    ctx.catalog.records["muon-xem.pdf"] = _record("muon-xem.pdf")
    _assert_not_found(_get(ctx, "/uploads/muon-xem.pdf"))


def test_directory_is_not_listed(ctx: Ctx) -> None:
    ctx.catalog.records["khoa"] = _record("khoa")
    _assert_not_found(_get(ctx, "/uploads/khoa", who="admin"))


def test_missing_catalog_denies_instead_of_serving(ctx: Ctx) -> None:
    del ctx.client.app.state.uploaded_file_catalog
    response = _get(ctx, "/uploads/quy-che-sv.pdf", who="admin")
    assert response.status_code == 503
