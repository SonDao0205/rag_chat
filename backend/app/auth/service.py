"""Nghiệp vụ đăng nhập, đăng xuất và đổi mật khẩu.

Phần này độc lập với PyJWT và bcrypt nhờ hai giao diện PasswordHasher,
TokenIssuer. Phiên tạo sau khi khóa hàng accounts, thu hồi mọi phiên khi
đổi mật khẩu. Sai thông tin và tài khoản khóa trả cùng 401 để không tiết
lộ trạng thái tài khoản.
"""

from __future__ import annotations

from datetime import timedelta

from fastapi import Request, Response

from app.auth import sessions
from app.auth.cookies import clear_session_cookie, set_session_cookie
from app.auth.crypto import PasswordHasher, TokenIssuer
from app.auth.identifiers import normalize_email
from app.auth.password_policy import validate_new_password
from app.auth.ports import AccountGateway
from app.auth.rate_limit import (
    LoginRateLimiter,
    enforce_login_rate_limit,
    login_rate_limit_key,
    request_client_host,
)
from app.core.db import DbConnection
from app.core.errors import ApiError
from app.core.timestamps import format_iso_utc

DEFAULT_SESSION_TTL = timedelta(hours=8)


def invalid_credentials() -> ApiError:
    return ApiError(401, "invalid_credentials", "Thông tin đăng nhập không đúng.")


class AuthService:
    """Ghép kho phiên, chính sách mật khẩu và cổng tài khoản."""

    def __init__(
        self,
        *,
        accounts: AccountGateway,
        hasher: PasswordHasher,
        issuer: TokenIssuer,
        rate_limiter: LoginRateLimiter,
        cookie_secure: bool,
        session_ttl: timedelta = DEFAULT_SESSION_TTL,
    ) -> None:
        self._accounts = accounts
        self._hasher = hasher
        self._issuer = issuer
        self._rate_limiter = rate_limiter
        self._cookie_secure = cookie_secure
        self._session_ttl = session_ttl

    def login(
        self,
        connection: DbConnection,
        request: Request,
        response: Response,
        *,
        email: str,
        password: str,
    ) -> dict[str, object]:
        """Kiểm tra giới hạn, mật khẩu và trạng thái rồi mở phiên mới."""
        normalized = normalize_email(email)
        enforce_login_rate_limit(self._rate_limiter, request, normalized)
        account = self._accounts.find_by_email(connection, normalized)
        if account is None:
            raise invalid_credentials()
        # Khóa hàng tài khoản rồi đọc lại để thao tác khóa, đổi role hoặc
        # đặt lại mật khẩu của Admin không chèn được giữa lúc kiểm tra và
        # lúc tạo phiên.
        sessions.lock_account(connection, account.user_id)
        locked = self._accounts.find_by_id(connection, account.user_id)
        if (
            locked is None
            or locked.status != "active"
            or not self._hasher.verify_password(password, locked.password_hash)
        ):
            raise invalid_credentials()
        account = locked
        self._rate_limiter.reset(login_rate_limit_key(normalized, request_client_host(request)))
        new_session = sessions.create_session(
            connection,
            user_id=account.user_id,
            ttl=self._session_ttl,
            user_agent=request.headers.get("user-agent"),
        )
        expires_in = max(1, int(self._session_ttl.total_seconds()))
        set_session_cookie(
            response,
            new_session.token,
            secure=self._cookie_secure,
            max_age=expires_in,
        )
        access_token = self._issuer.issue_access_token(
            user_id=account.user_id,
            session_id=new_session.session_id,
            role=account.role,
            is_change_pass=account.is_change_pass,
            expires_at=new_session.expires_at,
        )
        return {
            "access_token": access_token,
            "token_type": "Bearer",
            "expires_at": format_iso_utc(new_session.expires_at),
            "role": account.role,
            "is_change_pass": account.is_change_pass,
            "cohort": account.cohort,
            "user": account.as_payload(),
        }

    def logout(
        self,
        connection: DbConnection,
        response: Response,
        *,
        user_id: str,
        session_id: str,
    ) -> None:
        """Thu hồi phiên hiện hành và xóa cookie uploads_session."""
        sessions.revoke_session_of_user(
            connection,
            user_id=user_id,
            session_id=session_id,
        )
        clear_session_cookie(response, secure=self._cookie_secure)

    def change_password(
        self,
        connection: DbConnection,
        response: Response,
        *,
        user_id: str,
        current_password: str,
        new_password: str,
    ) -> None:
        """Đổi mật khẩu, đặt cờ đã đổi và thu hồi mọi phiên của tài khoản."""
        sessions.lock_account(connection, user_id)
        account = self._accounts.find_by_id(connection, user_id)
        if account is None or not self._hasher.verify_password(
            current_password, account.password_hash
        ):
            raise invalid_credentials()
        validate_new_password(new_password)
        new_hash = self._hasher.hash_password(new_password)
        if not self._accounts.set_password(
            connection,
            user_id=user_id,
            password_hash=new_hash,
            is_change_pass=True,
        ):
            raise ApiError(404, "not_found", "Không tìm thấy tài khoản.")
        sessions.revoke_all_sessions(connection, user_id)
        clear_session_cookie(response, secure=self._cookie_secure)
