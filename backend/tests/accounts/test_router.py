"""Test router /users theo hợp đồng auth.users_* phiên bản 1.0.0 đã duyệt.

Fixture gốc nằm ở worktree coordinator (contracts/auth/users_*.json, chưa
nằm trên origin/main), nên phần kỳ vọng được chép nguyên văn vào đây để
test chạy được độc lập. Khi coordinator ghép fixture vào repo, test
test_repo_fixtures_khop_ban_ky_vong sẽ đối chiếu hai bên và báo lệch.

App test dựng tối thiểu: middleware request_id, bộ xử lý lỗi chung và
router tài khoản với service giả, nên không cần PostgreSQL, bcrypt hay P1-B.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.accounts.repository import AccountNotFound
from app.accounts.router import AdminCaller, create_router
from app.accounts.service import AccountValidationError, EmailAlreadyExists
from app.accounts.upload import MAX_UPLOAD_BYTES
from app.core.errors import ApiError, register_error_handlers
from app.core.middleware import RequestIdMiddleware
from tests.accounts.fake_service import FakeAccountsService

APPROVED_VERSION = "1.0.0"
REPO_DOCS_ROOT = Path(__file__).resolve().parents[3]

CSV_CONTENT = (
    "email,full_name,role,cohort\n"
    "sv.moi.01@example.com,Nguyễn Văn Mới,student,K2023\n"
    "sinhvien.mau@example.com,Nguyễn Văn Mẫu,student,K2022\n"
    ",Thiếu Email,student,K2022\n"
)

# Kỳ vọng chép từ contracts/auth/*.json phiên bản 1.0.0 đã duyệt ở
# worktree coordinator. Chỉ giữ phần body của các phản hồi mà router này
# chịu trách nhiệm.

LIST_SUCCESS = {
    "items": [
        {
            "user_id": "usr_example_01",
            "email": "sinhvien.mau@example.com",
            "full_name": "Nguyễn Văn Mẫu",
            "role": "student",
            "cohort": "K2022",
            "status": "active",
            "is_change_pass": True,
        },
        {
            "user_id": "usr_example_02",
            "email": "giangvien.mau@example.com",
            "full_name": "Trần Thị Mẫu",
            "role": "lecturer",
            "cohort": None,
            "status": "active",
            "is_change_pass": False,
        },
        {
            "user_id": "usr_example_03",
            "email": "quantri.mau@example.com",
            "full_name": "Lê Văn Mẫu",
            "role": "admin",
            "cohort": None,
            "status": "locked",
            "is_change_pass": True,
        },
    ],
    "total": 3,
}

CREATE_REQUEST = {
    "email": "sv.moi@example.com",
    "full_name": "Phạm Văn Mẫu",
    "role": "student",
    "cohort": "K2023",
    "temporary_password": "MatKhauTamMau#01",
}

CREATE_CREATED = {
    "user": {
        "user_id": "usr_example_02",
        "email": "sv.moi@example.com",
        "full_name": "Phạm Văn Mẫu",
        "role": "student",
        "cohort": "K2023",
        "status": "active",
        "is_change_pass": False,
    }
}

IMPORTED = {
    "results": [
        {
            "row": 2,
            "status": "created",
            "email": "sv.moi.01@example.com",
            "user_id": "usr_example_04",
            "temporary_password": "TamMau01#k",
        },
        {
            "row": 3,
            "status": "duplicate",
            "email": "sinhvien.mau@example.com",
            "user_id": "usr_example_01",
            "error": {"code": "duplicate_account", "message": "Tài khoản đã tồn tại."},
        },
        {
            "row": 4,
            "status": "error",
            "email": "",
            "error": {"code": "invalid_row", "message": "Thiếu email."},
        },
    ],
    "summary": {"total": 3, "created": 1, "duplicate": 1, "errors": 1},
}

UPDATE_REQUEST = {
    "full_name": "Nguyễn Văn Mẫu",
    "role": "student",
    "cohort": "K2024",
    "status": "locked",
}

UPDATE_LOCKED = {
    "revoked_sessions": 2,
    "user": {
        "user_id": "usr_example_01",
        "email": "sinhvien.mau@example.com",
        "full_name": "Nguyễn Văn Mẫu",
        "role": "student",
        "cohort": "K2024",
        "status": "locked",
        "is_change_pass": True,
    },
}

RESET_SUCCESS = {
    "revoked_sessions": 2,
    "user_id": "usr_example_01",
    "status": "active",
    "is_change_pass": False,
}

UNAUTHENTICATED = {
    "code": "unauthenticated",
    "message": "Phiên đăng nhập không hợp lệ.",
}
FORBIDDEN = {"code": "forbidden", "message": "Tài khoản không có quyền quản trị."}
PASSWORD_CHANGE_REQUIRED = {
    "code": "password_change_required",
    "message": "Tài khoản phải đổi mật khẩu tạm trước khi dùng chức năng này.",
}

CREATE_INVALID = {
    "code": "invalid_input",
    "message": "Hồ sơ tài khoản thiếu hoặc sai trường bắt buộc.",
}
CREATE_EMAIL_EXISTS = {
    "code": "email_exists",
    "message": "Email đã được sử dụng cho một tài khoản khác.",
}
UPDATE_INVALID = {
    "code": "invalid_input",
    "message": "Họ tên, role, khóa tuyển sinh hoặc trạng thái tài khoản không hợp lệ.",
}
RESET_INVALID = {"code": "invalid_input", "message": "Mật khẩu tạm không hợp lệ."}
IMPORT_INVALID = {
    "code": "invalid_input",
    "message": "Tệp nhập sai cấu trúc hoặc thiếu cột bắt buộc.",
}
IMPORT_TOO_LARGE = {
    "code": "file_too_large",
    "message": "Tệp nhập vượt giới hạn kích thước.",
}
IMPORT_UNSUPPORTED = {
    "code": "unsupported_media_type",
    "message": "Chỉ chấp nhận tệp CSV cho thao tác nhập theo lô.",
}
NOT_FOUND = {"code": "not_found", "message": "Không tìm thấy tài khoản."}


class _StubConnection:
    """Kết nối giả, service giả không chạm dữ liệu nên chỉ cần tồn tại."""


class _StubPool:
    """Pool giả cấp một kết nối giả cho RequestContext."""

    def connection(self) -> Any:
        class _Lease:
            def __enter__(self) -> _StubConnection:
                return _StubConnection()

            def __exit__(self, *_: object) -> None:
                return None

        return _Lease()


def make_app(service: FakeAccountsService, require_admin: Any = None) -> FastAPI:
    app = FastAPI()
    app.state.db_pool = _StubPool()
    app.add_middleware(RequestIdMiddleware)
    register_error_handlers(app)
    app.include_router(create_router(service, require_admin=require_admin))
    return app


async def allow_admin() -> AdminCaller:
    return AdminCaller(user_id="usr_example_03")


def assert_error(response: Any, status: int, expected: dict[str, str]) -> None:
    assert response.status_code == status
    body = response.json()
    assert body["code"] == expected["code"]
    assert body["message"] == expected["message"]
    assert body["request_id"] == response.headers["X-Request-ID"]
    assert set(body) == {"code", "message", "request_id"}


@pytest.fixture
def service() -> FakeAccountsService:
    return FakeAccountsService()


@pytest.fixture
def admin_client(service: FakeAccountsService) -> Iterator[TestClient]:
    with TestClient(make_app(service, allow_admin)) as test_client:
        yield test_client


def test_list_matches_contract(admin_client: TestClient) -> None:
    response = admin_client.get("/users")
    assert response.status_code == 200
    assert response.json() == LIST_SUCCESS


def test_list_requires_session(service: FakeAccountsService) -> None:
    with TestClient(make_app(service)) as client:
        response = client.get("/users")
    assert_error(response, 401, UNAUTHENTICATED)


def test_default_dependency_rejects_non_admin(service: FakeAccountsService) -> None:
    """Principal không phải admin bị chặn khi chưa truyền dependency P1-B."""

    async def student_principal() -> AdminCaller:
        raise ApiError(403, "forbidden", "Tài khoản không có quyền quản trị.")

    with TestClient(make_app(service, student_principal)) as client:
        response = client.get("/users")
    assert_error(response, 403, FORBIDDEN)


def test_password_change_required_passes_through(service: FakeAccountsService) -> None:
    """Mã 403 password_change_required do dependency auth của P1-B ném ra."""

    async def change_required() -> AdminCaller:
        raise ApiError(403, "password_change_required", PASSWORD_CHANGE_REQUIRED["message"])

    with TestClient(make_app(service, change_required)) as client:
        responses = [
            client.get("/users"),
            client.post("/users", json=CREATE_REQUEST),
            client.patch("/users/usr_example_01", json=UPDATE_REQUEST),
            client.post("/users/usr_example_01/password-reset", json={"temporary_password": "x"}),
        ]
    for response in responses:
        assert_error(response, 403, PASSWORD_CHANGE_REQUIRED)


def test_create_matches_contract(admin_client: TestClient, service: FakeAccountsService) -> None:
    response = admin_client.post("/users", json=CREATE_REQUEST)
    assert response.status_code == 201
    assert response.json() == CREATE_CREATED
    assert service.created[0].email == CREATE_REQUEST["email"]
    assert service.created[0].temporary_password == CREATE_REQUEST["temporary_password"]


def test_create_email_exists(service: FakeAccountsService) -> None:
    service.create_error = EmailAlreadyExists("sv.moi@example.com")
    with TestClient(make_app(service, allow_admin)) as client:
        response = client.post("/users", json=CREATE_REQUEST)
    assert_error(response, 409, CREATE_EMAIL_EXISTS)


def test_create_validation_error(service: FakeAccountsService) -> None:
    service.create_error = AccountValidationError("Mật khẩu phải có ít nhất 10 ký tự.")
    with TestClient(make_app(service, allow_admin)) as client:
        response = client.post("/users", json=CREATE_REQUEST)
    assert_error(response, 422, CREATE_INVALID)


@pytest.mark.parametrize(
    "payload",
    [
        {"full_name": "Thiếu Email", "role": "student", "temporary_password": "MatKhauTamMau#01"},
        {"email": "sai-email", "full_name": "Sai Email", "role": "student"},
        {
            "email": "sv.moi@example.com",
            "full_name": "Sai Role",
            "role": "guest",
            "temporary_password": "MatKhauTamMau#01",
        },
        {"email": "sv.moi@example.com", "full_name": "Thừa Trường", "role": "student"},
        {"email": "sv.moi@example.com", "full_name": "", "role": "student"},
    ],
)
def test_create_invalid_input(admin_client: TestClient, payload: dict[str, Any]) -> None:
    response = admin_client.post("/users", json=payload)
    assert_error(response, 422, CREATE_INVALID)


def test_create_rejects_non_object_body(admin_client: TestClient) -> None:
    response = admin_client.post("/users", json=["khong-phai-object"])
    assert_error(response, 422, CREATE_INVALID)


def test_import_matches_contract(admin_client: TestClient, service: FakeAccountsService) -> None:
    response = admin_client.post(
        "/users/import",
        content=CSV_CONTENT.encode("utf-8"),
        headers={"Content-Type": "text/csv"},
    )
    assert response.status_code == 200
    assert response.json() == IMPORTED
    assert service.imported[0] == CSV_CONTENT.encode("utf-8")


def test_import_accepts_multipart(admin_client: TestClient) -> None:
    body = (
        b'--BOUNDARY\r\nContent-Disposition: form-data; name="file"; '
        b'filename="danh-sach-tai-khoan-mau.csv"\r\nContent-Type: text/csv\r\n\r\n'
        + CSV_CONTENT.encode("utf-8")
        + b"\r\n--BOUNDARY--\r\n"
    )
    response = admin_client.post(
        "/users/import",
        content=body,
        headers={"Content-Type": "multipart/form-data; boundary=BOUNDARY"},
    )
    assert response.status_code == 200
    assert response.json() == IMPORTED


def test_import_rejects_wrong_media_type(admin_client: TestClient) -> None:
    response = admin_client.post(
        "/users/import", content=b"{}", headers={"Content-Type": "application/json"}
    )
    assert_error(response, 415, IMPORT_UNSUPPORTED)


def test_import_rejects_oversized_file(admin_client: TestClient) -> None:
    response = admin_client.post(
        "/users/import",
        content=b"x" * (MAX_UPLOAD_BYTES + 1),
        headers={"Content-Type": "text/csv"},
    )
    assert_error(response, 413, IMPORT_TOO_LARGE)


def test_import_rejects_invalid_structure(service: FakeAccountsService) -> None:
    service.import_error = AccountValidationError("Thiếu cột bắt buộc: role")
    with TestClient(make_app(service, allow_admin)) as client:
        response = client.post(
            "/users/import",
            content=b"email,full_name\nsv@example.com,Mau\n",
            headers={"Content-Type": "text/csv"},
        )
    assert_error(response, 422, IMPORT_INVALID)


def test_patch_locked_matches_contract(
    admin_client: TestClient, service: FakeAccountsService
) -> None:
    response = admin_client.patch("/users/usr_example_01", json=UPDATE_REQUEST)
    assert response.status_code == 200
    assert response.json() == UPDATE_LOCKED
    assert service.updated[0][0] == "usr_example_01"


def test_patch_unlocked_has_no_revoked_sessions(admin_client: TestClient) -> None:
    response = admin_client.patch("/users/usr_example_01", json={"status": "active"})
    assert response.status_code == 200
    body = response.json()
    assert "revoked_sessions" not in body
    assert body["user"]["status"] == "active"
    assert body["user"]["cohort"] == "K2024"


def test_patch_role_changed_revokes_sessions(admin_client: TestClient) -> None:
    response = admin_client.patch(
        "/users/usr_example_01",
        json={"full_name": "Nguyễn Văn Mẫu", "role": "lecturer", "cohort": "K2024"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["revoked_sessions"] == 1
    assert body["user"]["role"] == "lecturer"
    assert "password_hash" not in json.dumps(body)
    assert "temporary_password" not in json.dumps(body)


def test_patch_user_not_found(service: FakeAccountsService) -> None:
    service.update_error = AccountNotFound("usr_khong_ton_tai")
    with TestClient(make_app(service, allow_admin)) as client:
        response = client.patch("/users/usr_khong_ton_tai", json={"status": "locked"})
    assert_error(response, 404, NOT_FOUND)


@pytest.mark.parametrize("payload", [{"role": "guest"}, {"status": "deleted"}, {"full_name": ""}])
def test_patch_invalid_input(admin_client: TestClient, payload: dict[str, Any]) -> None:
    response = admin_client.patch("/users/usr_example_01", json=payload)
    assert_error(response, 422, UPDATE_INVALID)


@pytest.mark.parametrize(
    "payload",
    [{}, {"role": None}, {"status": None}, {"cohort": ""}, {"cohort": "   "}, {"full_name": "  "}],
)
def test_patch_blank_or_empty_rejected(
    service: FakeAccountsService, payload: dict[str, Any]
) -> None:
    """Service từ chối payload rỗng hoặc trường cố tình để trống."""
    service.update_error = AccountValidationError("Trường cập nhật không hợp lệ.")
    with TestClient(make_app(service, allow_admin)) as client:
        response = client.patch("/users/usr_example_01", json=payload)
    assert_error(response, 422, UPDATE_INVALID)


def test_patch_unknown_field_rejected(admin_client: TestClient) -> None:
    response = admin_client.patch("/users/usr_example_01", json={"password_hash": "x"})
    assert_error(response, 422, UPDATE_INVALID)


def test_password_reset_matches_contract(
    admin_client: TestClient, service: FakeAccountsService
) -> None:
    request_body = {"temporary_password": "MatKhauTamMoi#02"}
    response = admin_client.post("/users/usr_example_01/password-reset", json=request_body)
    assert response.status_code == 200
    assert response.json() == RESET_SUCCESS
    assert service.reset[0] == ("usr_example_01", request_body["temporary_password"])


def test_password_reset_user_not_found(service: FakeAccountsService) -> None:
    service.reset_error = AccountNotFound("usr_khong_ton_tai")
    with TestClient(make_app(service, allow_admin)) as client:
        response = client.post(
            "/users/usr_khong_ton_tai/password-reset",
            json={"temporary_password": "MatKhauTamMoi#02"},
        )
    assert_error(response, 404, NOT_FOUND)


@pytest.mark.parametrize("payload", [{}, {"temporary_password": ""}, {"mat_khau": "abc"}])
def test_password_reset_invalid_input(admin_client: TestClient, payload: dict[str, Any]) -> None:
    response = admin_client.post("/users/usr_example_01/password-reset", json=payload)
    assert_error(response, 422, RESET_INVALID)


@pytest.mark.parametrize(
    ("contract_name", "response_name", "expected"),
    [
        ("users_list", "success", LIST_SUCCESS),
        ("users_create", "created", CREATE_CREATED),
        ("users_import", "imported", IMPORTED),
        ("users_update", "locked", UPDATE_LOCKED),
        ("users_password_reset", "success", RESET_SUCCESS),
    ],
)
def test_repo_fixtures_khop_ban_ky_vong(
    contract_name: str, response_name: str, expected: dict[str, Any]
) -> None:
    """Sau khi coordinator ghép fixture 1.0.0 vào repo, hai bản phải trùng nhau."""
    path = REPO_DOCS_ROOT / "contracts" / "auth" / f"{contract_name}.json"
    if not path.is_file():
        pytest.skip(f"Chưa có {path} trên nhánh này.")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("version") != APPROVED_VERSION or data.get("status") != "approved":
        pytest.skip("Fixture trong repo chưa phải bản 1.0.0 đã duyệt.")
    bodies = {item["name"]: item["body"] for item in data["responses"]}
    assert bodies[response_name] == expected
