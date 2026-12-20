"""Ghép module nền tảng: tài khoản, xác thực, thống kê, tài liệu và tệp nguồn.

Router đăng ký lúc tạo app, còn dịch vụ cần cấu hình và pool nên được dựng
trong setup của lifespan rồi gán vào app.state cho các router đọc.
"""

from __future__ import annotations

import logging
import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI

from app.accounts.passwords import BcryptPasswordHasher as AccountsHasher
from app.accounts.router import AdminCaller, create_router
from app.accounts.service import AccountsService
from app.accounts.sessions import SqlSessionRevoker
from app.auth.crypto import BcryptPasswordHasher, JwtCodec
from app.auth.dependencies import require_admin
from app.auth.gateway import SqlAccountGateway
from app.auth.principal import AuthPrincipal
from app.auth.rate_limit import LoginRateLimiter
from app.auth.router import router as auth_router
from app.auth.service import AuthService
from app.chat.module import CHAT_MODULE
from app.core.config import Settings
from app.core.modules import AppModule
from app.documents.files.module import FILES_MODULE
from app.documents.module import DOCUMENTS_MODULE
from app.stats.router import router as stats_router
from app.stats.service import StatsService

logger = logging.getLogger(__name__)


async def _admin_caller(
    principal: Annotated[AuthPrincipal, Depends(require_admin)],
) -> AdminCaller:
    return AdminCaller(user_id=principal.user_id)


def _accounts_router() -> APIRouter:
    service = AccountsService(AccountsHasher(), SqlSessionRevoker())
    return create_router(service, require_admin=_admin_caller)


async def _setup_auth(app: FastAPI) -> None:
    settings: Settings = app.state.settings
    if settings.auth_jwt_secret is not None:
        secret = settings.auth_jwt_secret.get_secret_value()
    else:
        # Không có khóa cấu hình thì sinh khóa ngẫu nhiên cho tiến trình này.
        # Token cũ mất hiệu lực khi khởi động lại, an toàn hơn khóa mặc định.
        secret = secrets.token_urlsafe(48)
        logger.warning("AUTH_JWT_SECRET chưa đặt, dùng khóa ngẫu nhiên cho tiến trình này.")
    codec = JwtCodec(secret)
    app.state.auth_token_verifier = codec
    app.state.auth_service = AuthService(
        accounts=SqlAccountGateway(),
        hasher=BcryptPasswordHasher(),
        issuer=codec,
        rate_limiter=LoginRateLimiter(),
        cookie_secure=settings.auth_cookie_secure,
    )


async def _setup_stats(app: FastAPI) -> None:
    app.state.stats_service = StatsService()


ACCOUNTS_MODULE = AppModule(name="accounts", router=_accounts_router())
AUTH_MODULE = AppModule(name="auth", router=auth_router, setup=_setup_auth)
STATS_MODULE = AppModule(name="stats", router=stats_router, setup=_setup_stats)

PLATFORM_MODULES: list[AppModule] = [
    ACCOUNTS_MODULE,
    AUTH_MODULE,
    STATS_MODULE,
    DOCUMENTS_MODULE,
    FILES_MODULE,
    CHAT_MODULE,
]
