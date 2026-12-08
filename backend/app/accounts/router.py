"""Router HTTP /users theo contracts/auth/users_*.json.

create_router() nhận AccountsService và dependency kiểm tra admin. Khi
ghép, người ghép truyền dependency auth của P1-B để dùng chung phiên,
kiểm tra role và mã 403 password_change_required. Không truyền thì dùng
default_require_admin đọc RequestContext.principal, phục vụ test riêng
của module và chạy được trước khi P1-B ghép.

Thân JSON được đọc và kiểm tra ngay trong route để mọi lỗi 422 trả đúng
thông báo của từng thao tác trong hợp đồng đã duyệt. Bộ xử lý lỗi chung
ở app/core/errors.py chỉ có một thông báo chung cho lỗi kiểm tra tham số.

Router không tự đăng ký vào app; người ghép thêm AppModule trong
app/core/modules.py.

Ghi chú kỹ thuật: tệp KHÔNG bật `from __future__ import annotations`. FastAPI
phân giải chú thích bằng tên trong module và không thấy được biến cục bộ của
`create_router`, nên nếu bật lại future import thì `Annotated[...]` chứa
`context_dependency`/`admin_dependency` sẽ hỏng và mọi route trả 422 vì
FastAPI coi các tham số đó là query bắt buộc. Đã có test router phủ điều này.
"""

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ValidationError

from app.accounts.passwords import PasswordHasherUnavailable
from app.accounts.repository import AccountNotFound
from app.accounts.schemas import (
    PasswordResetOut,
    PasswordResetRequest,
    UserCreateRequest,
    UserEnvelope,
    UserListOut,
    UserOut,
    UserUpdateRequest,
)
from app.accounts.service import (
    AccountsService,
    AccountValidationError,
    EmailAlreadyExists,
)
from app.accounts.upload import UploadError, read_csv_upload
from app.core.context import RequestContext, request_context
from app.core.errors import ApiError

CREATE_INVALID_MESSAGE = "Hồ sơ tài khoản thiếu hoặc sai trường bắt buộc."
UPDATE_INVALID_MESSAGE = "Họ tên, role, khóa tuyển sinh hoặc trạng thái tài khoản không hợp lệ."
RESET_INVALID_MESSAGE = "Mật khẩu tạm không hợp lệ."
IMPORT_INVALID_MESSAGE = "Tệp nhập sai cấu trúc hoặc thiếu cột bắt buộc."


@dataclass(frozen=True)
class AdminCaller:
    user_id: str


AdminDependency = Callable[..., Awaitable[AdminCaller]]


async def _read_payload[T: BaseModel](
    request: Request,
    model: type[T],
    invalid_message: str,
) -> T:
    """Đọc JSON và kiểm tra theo model, gom mọi lỗi về 422 của hợp đồng."""
    try:
        raw = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ApiError(422, "invalid_input", invalid_message) from exc
    if not isinstance(raw, dict):
        raise ApiError(422, "invalid_input", invalid_message)
    try:
        return model.model_validate(raw)
    except ValidationError as exc:
        raise ApiError(422, "invalid_input", invalid_message) from exc


def create_router(
    service: AccountsService,
    *,
    require_admin: AdminDependency | None = None,
) -> APIRouter:
    context_dependency = request_context()

    async def default_require_admin(
        ctx: Annotated[RequestContext, Depends(context_dependency)],
    ) -> AdminCaller:
        principal = ctx.principal
        if principal is None:
            raise ApiError(401, "unauthenticated", "Phiên đăng nhập không hợp lệ.")
        if principal.role != "admin":
            raise ApiError(403, "forbidden", "Tài khoản không có quyền quản trị.")
        return AdminCaller(user_id=principal.user_id)

    admin_dependency = require_admin if require_admin is not None else default_require_admin

    router = APIRouter(tags=["users"])

    @router.get("/users", response_model=UserListOut)
    async def list_users(
        ctx: Annotated[RequestContext, Depends(context_dependency)],
        _: Annotated[AdminCaller, Depends(admin_dependency)],
    ) -> UserListOut:
        accounts = service.list_accounts(ctx.connection)
        items = [UserOut.model_validate(account.to_public_dict()) for account in accounts]
        return UserListOut(items=items, total=len(items))

    @router.post("/users", response_model=UserEnvelope, status_code=201)
    async def create_user(
        request: Request,
        ctx: Annotated[RequestContext, Depends(context_dependency)],
        admin: Annotated[AdminCaller, Depends(admin_dependency)],
    ) -> UserEnvelope:
        payload = await _read_payload(request, UserCreateRequest, CREATE_INVALID_MESSAGE)
        try:
            account = service.create_account(
                ctx.connection,
                actor_user_id=admin.user_id,
                request_id=ctx.request_id,
                payload=payload,
            )
        except EmailAlreadyExists as exc:
            raise ApiError(
                409, "email_exists", "Email đã được sử dụng cho một tài khoản khác."
            ) from exc
        except AccountValidationError as exc:
            raise ApiError(422, "invalid_input", CREATE_INVALID_MESSAGE) from exc
        except PasswordHasherUnavailable as exc:
            raise ApiError(
                503, "service_unavailable", "Chưa cấu hình được thành phần băm mật khẩu."
            ) from exc
        return UserEnvelope(user=UserOut.model_validate(account.to_public_dict()))

    @router.post("/users/import")
    async def import_users(
        request: Request,
        ctx: Annotated[RequestContext, Depends(context_dependency)],
        admin: Annotated[AdminCaller, Depends(admin_dependency)],
    ) -> JSONResponse:
        try:
            content = await read_csv_upload(request)
        except UploadError as exc:
            raise ApiError(exc.status_code, exc.code, exc.message) from exc
        try:
            result = service.import_accounts(
                ctx.connection,
                actor_user_id=admin.user_id,
                request_id=ctx.request_id,
                content=content,
            )
        except AccountValidationError as exc:
            raise ApiError(422, "invalid_input", IMPORT_INVALID_MESSAGE) from exc
        except PasswordHasherUnavailable as exc:
            raise ApiError(
                503, "service_unavailable", "Chưa cấu hình được thành phần băm mật khẩu."
            ) from exc
        return JSONResponse(status_code=200, content=result.to_public_dict())

    @router.patch("/users/{user_id}")
    async def update_user(
        user_id: str,
        request: Request,
        ctx: Annotated[RequestContext, Depends(context_dependency)],
        admin: Annotated[AdminCaller, Depends(admin_dependency)],
    ) -> dict[str, Any]:
        payload = await _read_payload(request, UserUpdateRequest, UPDATE_INVALID_MESSAGE)
        try:
            result = service.update_account(
                ctx.connection,
                actor_user_id=admin.user_id,
                request_id=ctx.request_id,
                user_id=user_id,
                payload=payload,
            )
        except AccountNotFound as exc:
            raise ApiError(404, "not_found", "Không tìm thấy tài khoản.") from exc
        except AccountValidationError as exc:
            raise ApiError(422, "invalid_input", UPDATE_INVALID_MESSAGE) from exc
        return result.to_public_dict()

    @router.post("/users/{user_id}/password-reset", response_model=PasswordResetOut)
    async def reset_user_password(
        user_id: str,
        request: Request,
        ctx: Annotated[RequestContext, Depends(context_dependency)],
        admin: Annotated[AdminCaller, Depends(admin_dependency)],
    ) -> PasswordResetOut:
        payload = await _read_payload(request, PasswordResetRequest, RESET_INVALID_MESSAGE)
        try:
            result = service.reset_password(
                ctx.connection,
                actor_user_id=admin.user_id,
                request_id=ctx.request_id,
                user_id=user_id,
                temporary_password=payload.temporary_password,
            )
        except AccountNotFound as exc:
            raise ApiError(404, "not_found", "Không tìm thấy tài khoản.") from exc
        except AccountValidationError as exc:
            raise ApiError(422, "invalid_input", RESET_INVALID_MESSAGE) from exc
        except PasswordHasherUnavailable as exc:
            raise ApiError(
                503, "service_unavailable", "Chưa cấu hình được thành phần băm mật khẩu."
            ) from exc
        return PasswordResetOut(
            revoked_sessions=result.revoked_sessions,
            user_id=result.account.user_id,
            status=result.account.status.value,
            is_change_pass=result.account.is_change_pass,
        )

    return router
