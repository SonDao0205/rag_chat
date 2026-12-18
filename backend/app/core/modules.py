"""Cơ chế đăng ký module nghiệp vụ mà không phải sửa main.py.

Module mới (auth, documents, chat ở phase sau) tạo một AppModule gồm tên,
router và các hàm khởi tạo/giải phóng tài nguyên riêng, rồi thêm vào
MODULES bên dưới. main.py gọi register_module_routers khi tạo app, gọi
setup_modules trong lifespan sau khi tài nguyên chung sẵn sàng, và gọi
teardown_modules theo thứ tự ngược lại khi tắt. Hàm setup/teardown nhận
app để đọc tài nguyên chung tại app.state (settings, db_pool, thread_pool).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from fastapi import APIRouter, FastAPI


@dataclass(frozen=True)
class AppModule:
    name: str
    router: APIRouter | None = None
    setup: Callable[[FastAPI], Awaitable[None]] | None = None
    teardown: Callable[[FastAPI], Awaitable[None]] | None = None


def _platform_modules() -> list[AppModule]:
    # Nhập muộn vì app.platform cần AppModule ở trên.
    from app.platform import PLATFORM_MODULES

    return list(PLATFORM_MODULES)


MODULES: list[AppModule] = _platform_modules()


def register_module_routers(app: FastAPI) -> None:
    for module in MODULES:
        if module.router is not None:
            app.include_router(module.router)


async def setup_modules(app: FastAPI) -> None:
    for module in MODULES:
        if module.setup is not None:
            await module.setup(app)


async def teardown_modules(app: FastAPI) -> None:
    for module in reversed(MODULES):
        if module.teardown is not None:
            await module.teardown(app)
