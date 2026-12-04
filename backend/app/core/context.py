"""Ngữ cảnh request truyền kết nối DB, chủ thể đăng nhập và deadline.

Controller khai báo dependency để nhận RequestContext, ví dụ:

    @router.get("/vi-du")
    async def vi_du(ctx: Annotated[RequestContext, Depends(request_context())]) -> ...:
        ...

Route cần ngân sách riêng (như /chat 20 giây ở P3) dùng
Depends(request_context(budget_seconds=20.0)). Kết nối lấy từ pool và
trả lại sau khi request kết thúc. principal là None ở Phase 00, P1 sẽ
gán Principal từ phiên đăng nhập.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

from fastapi import Request
from psycopg import Connection
from psycopg_pool import ConnectionPool

DEFAULT_REQUEST_BUDGET_SECONDS = 30.0


@dataclass(frozen=True)
class Principal:
    """Chủ thể đăng nhập. P1 gán user_id, role và các nhóm đọc (cohorts)."""

    user_id: str
    role: str
    cohorts: tuple[str, ...] = field(default_factory=tuple)


@dataclass
class RequestContext:
    request_id: str
    connection: Connection
    principal: Principal | None
    deadline: float

    def remaining(self) -> float:
        """Số giây còn lại trước khi hết ngân sách, không âm."""
        return max(0.0, self.deadline - time.monotonic())


def request_context(
    budget_seconds: float = DEFAULT_REQUEST_BUDGET_SECONDS,
) -> Callable[[Request], Iterator[RequestContext]]:
    """Tạo dependency FastAPI cấp RequestContext với ngân sách thời gian cho trước."""

    def dependency(request: Request) -> Iterator[RequestContext]:
        pool: ConnectionPool = request.app.state.db_pool
        with pool.connection() as connection:
            yield RequestContext(
                request_id=request.state.request_id,
                connection=connection,
                principal=None,
                deadline=time.monotonic() + budget_seconds,
            )

    return dependency
