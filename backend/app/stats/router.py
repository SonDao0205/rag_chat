"""Router GET /admin/stats của Phase 01.

Chỉ admin đã đổi mật khẩu tạm gọi được. Không nhận tham số lọc ngày.
StatsService lấy từ app.state để người ghép truyền bộ đọc số liệu thật.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from psycopg_pool import ConnectionPool

from app.auth.dependencies import require_admin
from app.auth.principal import AuthPrincipal
from app.core.db import DbConnection
from app.core.errors import ApiError
from app.stats.service import StatsService

router = APIRouter(prefix="/admin", tags=["admin"])


def connection_scope(request: Request) -> Iterator[DbConnection]:
    """Một kết nối đọc từ pool chung cho toàn bộ phép đọc thống kê."""
    pool: ConnectionPool = request.app.state.db_pool
    with pool.connection() as connection:
        yield connection


def stats_service(request: Request) -> StatsService:
    """Lấy StatsService đã gán khi ghép, báo 503 khi chưa cấu hình."""
    service: StatsService | None = getattr(request.app.state, "stats_service", None)
    if service is None:
        raise ApiError(503, "service_unavailable", "Thống kê chưa được cấu hình.")
    return service


@router.get("/stats")
def admin_stats(
    request: Request,
    principal: Annotated[AuthPrincipal, Depends(require_admin)],
    connection: Annotated[DbConnection, Depends(connection_scope)],
    service: Annotated[StatsService, Depends(stats_service)],
) -> dict[str, Any]:
    """Trả khung 7 ngày Việt Nam cùng số tài khoản và trạng thái bộ thu thập.

    Hợp đồng admin.stats không nhận tham số lọc ngày nên mọi tham số truy
    vấn bị từ chối bằng 422 invalid_input thay vì âm thầm bỏ qua.
    """
    del principal
    if request.query_params:
        raise ApiError(422, "invalid_input", "Khoảng ngày thống kê không hợp lệ.")
    return service.build(connection)
