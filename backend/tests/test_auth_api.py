"""Kiểm tra router đăng nhập, đăng xuất và đổi mật khẩu với bộ giả.

Bộ băm mật khẩu và bộ ký token ở đây là giả lập trong kiểm thử, không
phải hiện thực thay thế bcrypt hay PyJWT. Chúng chỉ kiểm tra luồng phiên,
cookie và mã lỗi.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.auth.dependencies import TokenClaims
from app.auth.password_policy import validate_new_password
from app.auth.ports import LoginAccount
from app.auth.rate_limit import LoginRateLimiter
from app.auth.router import router
from app.auth.service import AuthService
from app.core.db import DbConnection
from app.core.errors import ApiError
from app.main import create_app
from tests.conftest import make_settings
from tests.w2_db import ACCOUNTS_DDL, run_worker_migrations, seed_account, worker_schema


class FakeHasher:
    """So khớp mật khẩu dạng plain:<giá trị> cho kiểm thử."""

    def hash_password(self, password: str) -> str:
        return f"plain:{password}"

    def verify_password(self, password: str, password_hash: str) -> bool:
        return password_hash == f"plain:{password}"


class FakeIssuer:
    def issue_access_token(
        self,
        *,
        user_id: str,
        session_id: str,
        role: str,
        is_change_pass: bool,
        expires_at: datetime,
    ) -> str:
        del role, is_change_pass, expires_at
        return f"jwt:{session_id}:{user_id}"


class FakeVerifier:
    def verify(self, token: str) -> TokenClaims:
        parts = token.split(":")
        if len(parts) != 3 or parts[0] != "jwt":
            raise ValueError("token giả không hợp lệ")
        return TokenClaims(
            user_id=parts[2],
            session_id=parts[1],
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        )


class SqlAccountGateway:
    """Cổng tài khoản tối thiểu trên bảng accounts của schema kiểm thử."""

    def find_by_email(self, connection: DbConnection, email: str) -> LoginAccount | None:
        row = connection.execute(
            """
            SELECT user_id, email, full_name, role, cohort, status, is_change_pass, password_hash
            FROM accounts WHERE email = %s
            """,
            (email,),
        ).fetchone()
        return _to_account(row)

    def find_by_id(self, connection: DbConnection, user_id: str) -> LoginAccount | None:
        row = connection.execute(
            """
            SELECT user_id, email, full_name, role, cohort, status, is_change_pass, password_hash
            FROM accounts WHERE user_id = %s
            """,
            (user_id,),
        ).fetchone()
        return _to_account(row)

    def set_password(
        self,
        connection: DbConnection,
        *,
        user_id: str,
        password_hash: str,
        is_change_pass: bool,
    ) -> bool:
        row = connection.execute(
            """
            UPDATE accounts
            SET password_hash = %s, is_change_pass = %s, updated_at = now()
            WHERE user_id = %s
            RETURNING user_id
            """,
            (password_hash, is_change_pass, user_id),
        ).fetchone()
        return row is not None


def _to_account(row: tuple[object, ...] | None) -> LoginAccount | None:
    if row is None:
        return None
    return LoginAccount(
        user_id=str(row[0]),
        email=str(row[1]),
        full_name=str(row[2]),
        role=str(row[3]),
        cohort=None if row[4] is None else str(row[4]),
        status=str(row[5]),
        is_change_pass=bool(row[6]),
        password_hash=str(row[7]),
    )


@pytest.fixture
def auth_app(
    test_database_url: str, tmp_path: Path
) -> Iterator[tuple[TestClient, str, AppWithState]]:
    with (
        worker_schema(test_database_url) as (_schema, dsn),
        psycopg.connect(dsn, autocommit=True) as seed,
    ):
        seed.execute(ACCOUNTS_DDL)
        run_worker_migrations(dsn, tmp_path)
        seed_account(
            seed,
            user_id="usr_01",
            email="sinhvien.mau@example.com",
            password_hash="plain:MatKhauMau#01",
        )
        seed_account(
            seed,
            user_id="usr_02",
            email="giangvien.mau@example.com",
            role="lecturer",
            is_change_pass=False,
            cohort=None,
        )
        settings = make_settings(tmp_path, database_url=dsn)
        app = create_app(settings)
        # Worker 2 không sửa core/modules.py dùng chung, nên test tự gắn
        # router vào app giống bước người ghép sẽ làm.
        app.include_router(router)
        with TestClient(app) as client:
            app.state.auth_token_verifier = FakeVerifier()
            app.state.auth_service = AuthService(
                accounts=SqlAccountGateway(),
                hasher=FakeHasher(),
                issuer=FakeIssuer(),
                rate_limiter=LoginRateLimiter(max_attempts=3, window_seconds=60),
                cookie_secure=True,
            )
            yield client, dsn, AppWithState(app)


class AppWithState:
    def __init__(self, app: FastAPI) -> None:
        self.app = app


def test_login_sets_cookie_and_returns_profile(
    auth_app: tuple[TestClient, str, AppWithState],
) -> None:
    client, _dsn, _state = auth_app
    response = client.post(
        "/auth/login",
        json={"email": "  SinhVien.Mau@Example.com ", "password": "MatKhauMau#01"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "Bearer"
    assert body["role"] == "student"
    assert body["is_change_pass"] is True
    assert body["user"]["email"] == "sinhvien.mau@example.com"
    assert body["expires_at"].endswith("Z")
    cookie = response.headers["set-cookie"]
    assert "uploads_session=" in cookie
    assert "Path=/uploads/" in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie.replace("samesite", "SameSite")


def test_login_wrong_password_and_locked_share_401(
    auth_app: tuple[TestClient, str, AppWithState],
) -> None:
    client, dsn, _state = auth_app
    wrong = client.post(
        "/auth/login",
        json={"email": "sinhvien.mau@example.com", "password": "sai-mat-khau"},
    )
    assert wrong.status_code == 401
    assert wrong.json()["code"] == "invalid_credentials"
    with psycopg.connect(dsn, autocommit=True) as seed:
        seed.execute("UPDATE accounts SET status = 'locked' WHERE user_id = 'usr_01'")
    locked = client.post(
        "/auth/login",
        json={"email": "sinhvien.mau@example.com", "password": "MatKhauMau#01"},
    )
    assert locked.status_code == 401
    assert locked.json()["code"] == "invalid_credentials"


def test_login_rate_limited_has_retry_after(
    auth_app: tuple[TestClient, str, AppWithState],
) -> None:
    client, _dsn, _state = auth_app
    payload = {"email": "chua-ton-tai@example.com", "password": "sai-mat-khau"}
    for _ in range(3):
        assert client.post("/auth/login", json=payload).status_code == 401
    limited = client.post("/auth/login", json=payload)
    assert limited.status_code == 429
    assert limited.json()["code"] == "rate_limited"
    assert int(limited.headers["retry-after"]) >= 1


def test_logout_revokes_session(
    auth_app: tuple[TestClient, str, AppWithState],
) -> None:
    client, _dsn, _state = auth_app
    token = _login(client, "sinhvien.mau@example.com", "MatKhauMau#01")
    response = client.post("/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 204
    again = client.post("/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert again.status_code == 401
    assert again.json()["code"] == "unauthenticated"


def test_password_change_sets_flag_and_revokes(
    auth_app: tuple[TestClient, str, AppWithState],
) -> None:
    client, dsn, _state = auth_app
    token = _login(client, "sinhvien.mau@example.com", "MatKhauMau#01")
    response = client.post(
        "/auth/password/change",
        headers={"Authorization": f"Bearer {token}"},
        json={"current_password": "MatKhauMau#01", "new_password": "MatKhauMoi#02"},
    )
    assert response.status_code == 204
    with psycopg.connect(dsn, autocommit=True) as conn:
        row = conn.execute(
            "SELECT is_change_pass, password_hash FROM accounts WHERE user_id = 'usr_01'"
        ).fetchone()
        active = conn.execute(
            "SELECT count(*) FROM auth_sessions WHERE revoked_at IS NULL"
        ).fetchone()
    assert row is not None and row[0] is True
    assert row[1] == "plain:MatKhauMoi#02"
    assert active is not None and active[0] == 0
    stale = client.post("/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert stale.status_code == 401


def test_password_change_wrong_current(
    auth_app: tuple[TestClient, str, AppWithState],
) -> None:
    client, _dsn, _state = auth_app
    token = _login(client, "sinhvien.mau@example.com", "MatKhauMau#01")
    response = client.post(
        "/auth/password/change",
        headers={"Authorization": f"Bearer {token}"},
        json={"current_password": "sai", "new_password": "MatKhauMoi#02"},
    )
    assert response.status_code == 401
    assert response.json()["code"] == "invalid_credentials"


def test_short_new_password_is_422(
    auth_app: tuple[TestClient, str, AppWithState],
) -> None:
    client, _dsn, _state = auth_app
    token = _login(client, "sinhvien.mau@example.com", "MatKhauMau#01")
    response = client.post(
        "/auth/password/change",
        headers={"Authorization": f"Bearer {token}"},
        json={"current_password": "MatKhauMau#01", "new_password": "ngan"},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_input"


def test_router_registered_paths() -> None:
    paths = {route.path for route in router.routes}
    assert paths == {"/auth/login", "/auth/logout", "/auth/password/change"}


def test_password_policy_bounds() -> None:
    validate_new_password("MatKhauMau#01")
    with pytest.raises(ApiError):
        validate_new_password("           ")


def _login(client: TestClient, email: str, password: str) -> str:
    response = client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return str(response.json()["access_token"])
