"""Hiện thực AccountGateway trên bảng accounts của P1-A."""

from __future__ import annotations

from app.auth.ports import LoginAccount
from app.core.db import DbConnection

_COLUMNS = "user_id, email, full_name, role, cohort, status, is_change_pass, password_hash"


class SqlAccountGateway:
    """Đọc tài khoản đăng nhập và đặt mật khẩu mới trên bảng accounts."""

    def find_by_email(self, connection: DbConnection, email: str) -> LoginAccount | None:
        row = connection.execute(
            f"SELECT {_COLUMNS} FROM accounts WHERE email = %s", (email,)
        ).fetchone()
        return _to_account(row)

    def find_by_id(self, connection: DbConnection, user_id: str) -> LoginAccount | None:
        row = connection.execute(
            f"SELECT {_COLUMNS} FROM accounts WHERE user_id = %s", (user_id,)
        ).fetchone()
        return _to_account(row)

    def set_password(
        self,
        connection: DbConnection,
        *,
        user_id: str,
        password_hash: str,
        is_change_pass: bool,
    ) -> bool:
        row = connection.execute(
            """
            UPDATE accounts
            SET password_hash = %s, is_change_pass = %s, updated_at = now()
            WHERE user_id = %s
            RETURNING user_id
            """,
            (password_hash, is_change_pass, user_id),
        ).fetchone()
        return row is not None


def _to_account(row: tuple[object, ...] | None) -> LoginAccount | None:
    if row is None:
        return None
    return LoginAccount(
        user_id=str(row[0]),
        email=str(row[1]),
        full_name=str(row[2]),
        role=str(row[3]),
        cohort=None if row[4] is None else str(row[4]),
        status=str(row[5]),
        is_change_pass=bool(row[6]),
        password_hash=str(row[7]),
    )
