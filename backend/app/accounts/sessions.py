"""Điểm nối thu hồi phiên cho P1-A.

Phiên đăng nhập thuộc P1-B (backend/app/auth/). P1-A cần thu hồi phiên
trong cùng giao dịch khi khóa tài khoản, đổi role, đổi hoặc đặt lại mật
khẩu, nên định nghĩa SessionRevoker ở đây và để người ghép truyền bản
triển khai thật của P1-B vào AccountsService.

SqlSessionRevoker là bản mặc định dùng được ngay khi P1-B có bảng
auth_sessions theo tên đã ghi trong docs. Nếu bảng chưa tồn tại (ví dụ
chạy test riêng của accounts) nó trả 0 và không tạo bảng, để không đụng
schema của module khác.
"""

from __future__ import annotations

from typing import Any, Protocol

from psycopg import Connection

SESSION_TABLE = "auth_sessions"


class SessionRevoker(Protocol):
    def revoke_all(self, connection: Connection[Any], user_id: str) -> int: ...


class SqlSessionRevoker:
    """Xóa mọi phiên của một tài khoản, trả về số phiên đã thu hồi."""

    def revoke_all(self, connection: Connection[Any], user_id: str) -> int:
        exists = connection.execute(
            "SELECT to_regclass(%s) IS NOT NULL", (SESSION_TABLE,)
        ).fetchone()
        if not exists or not exists[0]:
            return 0
        deleted = connection.execute(
            f"DELETE FROM {SESSION_TABLE} WHERE user_id = %s",
            (user_id,),
        ).rowcount
        return max(deleted, 0)
