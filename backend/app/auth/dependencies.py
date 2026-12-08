"""Dependency FastAPI kiểm tra phiên, role và cờ đổi mật khẩu tạm.

Yêu cầu thiếu phiên hoặc phiên hết hạn trả 401 unauthenticated. Tài khoản
chưa đổi mật khẩu tạm nhận 403 password_change_required ở mọi API bảo vệ
trừ đổi mật khẩu và đăng xuất. Thiếu quyền admin trả 403 forbidden.

Token là JWT do app.auth.crypto.TokenIssuer ký. Gói này chưa cài PyJWT
nên phần giải mã nằm sau giao diện AccessTokenVerifier, gán vào
app.state.auth_token_verifier khi thư viện được duyệt.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, cast

from fastapi import Request
from psycopg_pool import ConnectionPool

from app.auth.cookies import SESSION_COOKIE_NAME
from app.auth.principal import AuthPrincipal
from app.auth.sessions import SessionRecord, find_active_session, find_session_by_id
from app.core.errors import ApiError


@dataclass(frozen=True)
class TokenClaims:
    """Claim tối thiểu đọc từ access token sau khi xác minh chữ ký."""

    user_id: str
    session_id: str
    expires_at: datetime


class AccessTokenVerifier(Protocol):
    """Xác minh chữ ký và hạn của access token, hiện thực bằng PyJWT."""

    def verify(self, token: str) -> TokenClaims: ...


def unauthenticated() -> ApiError:
    return ApiError(401, "unauthenticated", "Phiên đăng nhập không hợp lệ.")


def password_change_required() -> ApiError:
    return ApiError(
        403,
        "password_change_required",
        "Tài khoản phải đổi mật khẩu tạm trước khi dùng chức năng này.",
    )


def forbidden_admin() -> ApiError:
    return ApiError(403, "forbidden", "Tài khoản không có quyền quản trị.")


def _bearer_token(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    scheme, _, value = header.partition(" ")
    if scheme.lower() != "bearer" or not value.strip():
        return None
    return value.strip()


def _verifier(request: Request) -> AccessTokenVerifier:
    verifier = cast(
        "AccessTokenVerifier | None",
        getattr(request.app.state, "auth_token_verifier", None),
    )
    if verifier is None:
        # Chưa cài PyJWT nên chưa xác minh được chữ ký. Báo rõ cấu hình
        # thiếu thay vì chấp nhận token chưa kiểm tra.
        raise ApiError(503, "service_unavailable", "Xác thực chưa được cấu hình.")
    return verifier


def _record_from_bearer(request: Request, token: str) -> SessionRecord | None:
    claims = _verifier(request).verify(token)
    pool: ConnectionPool = request.app.state.db_pool
    with pool.connection() as connection:
        record = find_session_by_id(connection, claims.session_id)
    if record is None or record.user_id != claims.user_id:
        return None
    return record


def _record_from_cookie(request: Request, token: str) -> SessionRecord | None:
    """Cookie là token phiên opaque, tra thẳng theo digest SHA-256."""
    pool: ConnectionPool = request.app.state.db_pool
    with pool.connection() as connection:
        return find_active_session(connection, token)


def _resolve_principal(request: Request, *, allow_cookie: bool) -> AuthPrincipal:
    bearer = _bearer_token(request)
    if bearer is not None:
        record = _record_from_bearer(request, bearer)
    elif allow_cookie:
        cookie = request.cookies.get(SESSION_COOKIE_NAME, "").strip()
        record = _record_from_cookie(request, cookie) if cookie else None
    else:
        record = None
    if record is None or record.status != "active":
        raise unauthenticated()
    return AuthPrincipal(
        user_id=record.user_id,
        role=record.role,
        is_change_pass=record.is_change_pass,
        cohort=record.cohort,
        session_id=record.session_id,
    )


def require_principal(request: Request) -> AuthPrincipal:
    """Bắt buộc phiên hợp lệ, cho phép cả API đổi mật khẩu và đăng xuất."""
    return _resolve_principal(request, allow_cookie=False)


def require_active_principal(request: Request) -> AuthPrincipal:
    """Bắt buộc phiên hợp lệ và tài khoản đã đổi mật khẩu tạm."""
    principal = _resolve_principal(request, allow_cookie=False)
    if not principal.is_change_pass:
        raise password_change_required()
    return principal


def require_uploads_principal(request: Request) -> AuthPrincipal:
    """Dependency cho /uploads/, nhận token từ cookie phạm vi /uploads/."""
    principal = _resolve_principal(request, allow_cookie=True)
    if not principal.is_change_pass:
        raise password_change_required()
    return principal


def require_admin(request: Request) -> AuthPrincipal:
    """Chỉ admin đã đổi mật khẩu tạm được gọi API quản trị."""
    principal = require_active_principal(request)
    if principal.role != "admin":
        raise forbidden_admin()
    return principal
