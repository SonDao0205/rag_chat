"""Điểm vào FastAPI của backend RAG PTIT.

Chạy từ thư mục backend với một worker:

    uvicorn app.main:app --workers 1

Lifespan khởi tạo tài nguyên chung một lần (settings, connection pool
psycopg_pool, thread pool có giới hạn) và đóng khi tắt. Module nghiệp vụ
đăng ký qua app/core/modules.py, không cần sửa tệp này.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from psycopg_pool import ConnectionPool

from app.core.config import Settings, ensure_directories, load_settings
from app.core.errors import register_error_handlers
from app.core.middleware import RequestIdMiddleware
from app.core.modules import register_module_routers, setup_modules, teardown_modules
from app.core.runtime import create_thread_pool, run_sync

logger = logging.getLogger(__name__)


def check_database(pool: ConnectionPool) -> str:
    """Kiểm tra nhẹ kết nối DB cho /health, chạy trong thread pool."""
    try:
        with pool.connection(timeout=2.0) as connection:
            connection.execute("SELECT 1")
    except Exception:
        logger.warning("Kiểm tra DB trong /health thất bại", exc_info=True)
        return "unavailable"
    return "ok"


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings if settings is not None else load_settings()
    ensure_directories(resolved)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        pool = ConnectionPool(
            resolved.database_url,
            min_size=1,
            max_size=resolved.thread_pool_size,
            open=False,
            name="app-db",
        )
        pool.open(wait=False)
        executor = create_thread_pool(resolved.thread_pool_size)
        app.state.db_pool = pool
        app.state.thread_pool = executor
        await setup_modules(app)
        try:
            yield
        finally:
            await teardown_modules(app)
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, pool.close)
            await loop.run_in_executor(None, executor.shutdown)

    app = FastAPI(title="RAG PTIT Backend", lifespan=lifespan)
    app.state.settings = resolved
    if resolved.cors_allowed_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=resolved.cors_allowed_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    app.add_middleware(RequestIdMiddleware)
    register_error_handlers(app)
    register_module_routers(app)

    @app.get("/health")
    async def health(request: Request) -> dict[str, str]:
        database = await run_sync(request, check_database, request.app.state.db_pool)
        return {"status": "ok", "database": database}

    return app


# uvicorn app.main:app chỉ tạo app khi chạy server. Tạo lười để import
# module (ví dụ khi pytest thu thập test) không đòi cấu hình ngay.
_app: FastAPI | None = None


def __getattr__(name: str) -> FastAPI:
    global _app
    if name == "app":
        if _app is None:
            _app = create_app()
        return _app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
