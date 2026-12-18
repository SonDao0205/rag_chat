"""Router xác thực của Phase 01.

Ba route đúng hợp đồng approved là POST /auth/login, POST /auth/logout và
POST /auth/password/change. Router chưa tự thêm vào MODULES, người ghép
đăng ký. Các dịch vụ phụ thuộc lấy từ app.state để kiểm thử thay được bộ
băm mật khẩu và bộ ký token giả.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field

from app.auth.dependencies import require_principal
from app.auth.principal import AuthPrincipal
from app.auth.service import AuthService
from app.core.db import DbConnection
from app.core.errors import ApiError

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    """Body đăng nhập, email được chuẩn hóa tiếp trong dịch vụ."""

    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=128)


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=1, max_length=128)


def connection_scope(request: Request) -> Iterator[DbConnection]:
    """Mở một kết nối từ pool chung, commit khi route thành công."""
    pool: ConnectionPool = request.app.state.db_pool
    with pool.connection() as connection:
        yield connection


def auth_service(request: Request) -> AuthService:
    """Lấy AuthService đã gán khi ghép, báo 503 khi chưa cấu hình."""
    service: AuthService | None = getattr(request.app.state, "auth_service", None)
    if service is None:
        raise ApiError(503, "service_unavailable", "Xác thực chưa được cấu hình.")
    return service


@router.post("/login")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    connection: Annotated[DbConnection, Depends(connection_scope)],
    service: Annotated[AuthService, Depends(auth_service)],
) -> dict[str, Any]:
    """Đăng nhập bằng email và mật khẩu, mở phiên và trả JWT cùng cookie."""
    return service.login(
        connection,
        request,
        response,
        email=payload.email,
        password=payload.password,
    )


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    response: Response,
    principal: Annotated[AuthPrincipal, Depends(require_principal)],
    connection: Annotated[DbConnection, Depends(connection_scope)],
    service: Annotated[AuthService, Depends(auth_service)],
) -> Response:
    """Thu hồi phiên hiện hành và xóa cookie uploads_session."""
    service.logout(
        connection,
        response,
        user_id=principal.user_id,
        session_id=principal.session_id,
    )
    response.status_code = 204
    return response


@router.post("/password/change", status_code=204)
def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    response: Response,
    principal: Annotated[AuthPrincipal, Depends(require_principal)],
    connection: Annotated[DbConnection, Depends(connection_scope)],
    service: Annotated[AuthService, Depends(auth_service)],
) -> Response:
    """Đổi mật khẩu, đặt cờ is_change_pass và thu hồi mọi phiên."""
    service.change_password(
        connection,
        response,
        user_id=principal.user_id,
        current_password=payload.current_password,
        new_password=payload.new_password,
    )
    response.status_code = 204
    return response
