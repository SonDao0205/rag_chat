"""Repository của tài khoản và nhật ký quản trị.

Dùng đúng kết nối psycopg mà request đang mở, để thao tác tài khoản và
thu hồi phiên (do P1-B cung cấp) nằm trong cùng một giao dịch. Mọi thao
tác đổi role, khóa, đổi hoặc đặt lại mật khẩu đều khóa hàng accounts
bằng SELECT ... FOR UPDATE trước khi chạm bảng phiên, giữ thứ tự khóa
thống nhất với P1-B.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from psycopg import Connection, errors
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.accounts.models import Account, AccountCounts, Role, Status

SELECT_COLUMNS = """
    user_id, email, full_name, role, cohort, status, is_change_pass,
    password_hash, created_at, updated_at
"""


class DuplicateEmail(Exception):
    """Email đã tồn tại ở tài khoản khác."""


class AccountNotFound(Exception):
    """Không tìm thấy tài khoản theo điều kiện tra cứu."""


@dataclass(frozen=True)
class NewAccount:
    user_id: str
    email: str
    full_name: str
    role: Role
    cohort: str | None
    password_hash: str


@dataclass(frozen=True)
class AccountChanges:
    full_name: str | None = None
    role: Role | None = None
    cohort: str | None = None
    cohort_provided: bool = False
    status: Status | None = None


class AccountRepository:
    """Truy vấn accounts và admin_audit_log trên kết nối của request."""

    def __init__(self, connection: Connection[Any]) -> None:
        self._connection = connection

    def find_by_email(self, email: str) -> Account | None:
        with self._connection.cursor(row_factory=dict_row) as cursor:
            row = cursor.execute(
                f"SELECT {SELECT_COLUMNS} FROM accounts WHERE email = %s",
                (email,),
            ).fetchone()
        return None if row is None else Account.from_row(row)

    def find_by_id(self, user_id: str) -> Account | None:
        with self._connection.cursor(row_factory=dict_row) as cursor:
            row = cursor.execute(
                f"SELECT {SELECT_COLUMNS} FROM accounts WHERE user_id = %s",
                (user_id,),
            ).fetchone()
        return None if row is None else Account.from_row(row)

    def lock_by_id(self, user_id: str) -> Account | None:
        """Đọc và khóa hàng accounts tới hết giao dịch hiện tại."""
        with self._connection.cursor(row_factory=dict_row) as cursor:
            row = cursor.execute(
                f"SELECT {SELECT_COLUMNS} FROM accounts WHERE user_id = %s FOR UPDATE",
                (user_id,),
            ).fetchone()
        return None if row is None else Account.from_row(row)

    def list_accounts(self) -> list[Account]:
        with self._connection.cursor(row_factory=dict_row) as cursor:
            rows = cursor.execute(
                f"SELECT {SELECT_COLUMNS} FROM accounts ORDER BY email"
            ).fetchall()
        return [Account.from_row(row) for row in rows]

    def create(self, account: NewAccount) -> Account:
        try:
            with self._connection.cursor(row_factory=dict_row) as cursor:
                row = cursor.execute(
                    f"""
                    INSERT INTO accounts
                        (user_id, email, full_name, role, cohort, password_hash)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING {SELECT_COLUMNS}
                    """,
                    (
                        account.user_id,
                        account.email,
                        account.full_name,
                        account.role.value,
                        account.cohort,
                        account.password_hash,
                    ),
                ).fetchone()
        except errors.UniqueViolation as exc:
            raise DuplicateEmail(account.email) from exc
        if row is None:
            raise RuntimeError("INSERT accounts không trả về bản ghi nào.")
        return Account.from_row(row)

    def update_locked(self, account: Account, changes: AccountChanges) -> Account:
        """Cập nhật hồ sơ của hàng đã khóa bằng lock_by_id."""
        with self._connection.cursor(row_factory=dict_row) as cursor:
            row = cursor.execute(
                f"""
                UPDATE accounts
                SET full_name = %s,
                    role = %s,
                    cohort = %s,
                    status = %s,
                    updated_at = now()
                WHERE user_id = %s
                RETURNING {SELECT_COLUMNS}
                """,
                (
                    changes.full_name if changes.full_name is not None else account.full_name,
                    (changes.role or account.role).value,
                    changes.cohort if changes.cohort_provided else account.cohort,
                    (changes.status or account.status).value,
                    account.user_id,
                ),
            ).fetchone()
        if row is None:
            raise AccountNotFound(account.user_id)
        return Account.from_row(row)

    def set_password(self, user_id: str, password_hash: str, *, is_change_pass: bool) -> Account:
        """Đặt hash mới và cờ đổi mật khẩu. is_change_pass=false là mật khẩu tạm."""
        with self._connection.cursor(row_factory=dict_row) as cursor:
            row = cursor.execute(
                f"""
                UPDATE accounts
                SET password_hash = %s,
                    is_change_pass = %s,
                    updated_at = now()
                WHERE user_id = %s
                RETURNING {SELECT_COLUMNS}
                """,
                (password_hash, is_change_pass, user_id),
            ).fetchone()
        if row is None:
            raise AccountNotFound(user_id)
        return Account.from_row(row)

    def set_change_pass(self, user_id: str, is_change_pass: bool) -> Account:
        with self._connection.cursor(row_factory=dict_row) as cursor:
            row = cursor.execute(
                f"""
                UPDATE accounts
                SET is_change_pass = %s, updated_at = now()
                WHERE user_id = %s
                RETURNING {SELECT_COLUMNS}
                """,
                (is_change_pass, user_id),
            ).fetchone()
        if row is None:
            raise AccountNotFound(user_id)
        return Account.from_row(row)

    def count_by_role_and_status(self) -> AccountCounts:
        with self._connection.cursor() as cursor:
            rows: Sequence[tuple[str, str, int]] = cursor.execute(
                """
                SELECT role, status, count(*)::int
                FROM accounts
                GROUP BY role, status
                """
            ).fetchall()
        by_role = {role.value: 0 for role in Role}
        by_status = {status.value: 0 for status in Status}
        total = 0
        for role, status, count in rows:
            by_role[role] = by_role.get(role, 0) + count
            by_status[status] = by_status.get(status, 0) + count
            total += count
        return AccountCounts(total=total, by_role=by_role, by_status=by_status)

    def next_user_id(self) -> str:
        """Sinh user_id dạng usr_<hex>; khoảng trống nhỏ nên thử lại khi trùng."""
        return f"usr_{uuid4().hex}"

    def write_audit(
        self,
        *,
        actor_user_id: str | None,
        action: str,
        result: str,
        target_user_id: str | None = None,
        target_email: str | None = None,
        request_id: str | None = None,
        detail: dict[str, object] | None = None,
    ) -> None:
        """Ghi nhật ký quản trị. Không nhận mật khẩu hay hash trong detail."""
        with self._connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO admin_audit_log
                    (actor_user_id, action, target_user_id, target_email, result,
                     request_id, detail)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    actor_user_id,
                    action,
                    target_user_id,
                    target_email,
                    result,
                    request_id,
                    None if detail is None else Jsonb(detail),
                ),
            )
