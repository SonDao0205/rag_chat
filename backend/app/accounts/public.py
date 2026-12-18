"""Giao diện đọc/ghi tài khoản bàn giao cho P1-B, P2-D và P3-C.

Mọi hàm nhận kết nối psycopg của request để ghép được vào giao dịch sẵn
có của phía gọi. P1-B dùng find_account_by_email và find_account_by_id khi
đăng nhập, cập nhật hash và cờ khi người dùng đổi mật khẩu. P1-D dùng
count_accounts_by_role_and_status cho admin.stats.
"""

from __future__ import annotations

from typing import Any

from psycopg import Connection

from app.accounts.models import (
    Account,
    AccountCounts,
    Role,
    Status,
    normalize_email,
    role_meets,
)
from app.accounts.repository import AccountRepository

__all__ = [
    "Account",
    "AccountCounts",
    "Role",
    "Status",
    "count_accounts_by_role_and_status",
    "find_account_by_email",
    "find_account_by_id",
    "mark_password_changed",
    "normalize_email",
    "role_meets",
    "update_password_hash",
]


def find_account_by_email(connection: Connection[Any], email: str) -> Account | None:
    """Đọc tài khoản theo email sau khi chuẩn hóa chữ thường."""
    return AccountRepository(connection).find_by_email(normalize_email(email))


def find_account_by_id(connection: Connection[Any], user_id: str) -> Account | None:
    return AccountRepository(connection).find_by_id(user_id)


def update_password_hash(
    connection: Connection[Any],
    user_id: str,
    password_hash: str,
    *,
    is_change_pass: bool,
) -> Account:
    """Ghi hash mới. is_change_pass=false đánh dấu mật khẩu tạm."""
    return AccountRepository(connection).set_password(
        user_id, password_hash, is_change_pass=is_change_pass
    )


def mark_password_changed(connection: Connection[Any], user_id: str) -> Account:
    """Người dùng đổi mật khẩu xong: đặt is_change_pass=true."""
    return AccountRepository(connection).set_change_pass(user_id, True)


def count_accounts_by_role_and_status(connection: Connection[Any]) -> AccountCounts:
    """Số tài khoản theo role và trạng thái cho GET /admin/stats (P1-D)."""
    return AccountRepository(connection).count_by_role_and_status()
