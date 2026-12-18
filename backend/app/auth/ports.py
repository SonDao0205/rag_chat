"""Biên giao diện với tài khoản do P1-A sở hữu.

Gói auth không tự định nghĩa lại bảng accounts, không đoán tên cột mật
khẩu. P1-A cung cấp AccountGateway, người ghép gán vào app.state khi
đăng ký router. Nhờ vậy P1-B chạy được với bộ giả trong kiểm thử và ghép
thật khi P1-A xong.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from app.core.db import DbConnection


@dataclass(frozen=True)
class LoginAccount:
    """Tài khoản cần cho đăng nhập, gồm mật khẩu đã băm do P1-A giữ."""

    user_id: str
    email: str
    full_name: str
    role: str
    cohort: str | None
    status: str
    is_change_pass: bool
    password_hash: str

    def as_payload(self) -> dict[str, object]:
        """Hồ sơ trả trong phản hồi đăng nhập, không gồm mật khẩu."""
        return {
            "user_id": self.user_id,
            "email": self.email,
            "full_name": self.full_name,
            "role": self.role,
            "cohort": self.cohort,
            "status": self.status,
            "is_change_pass": self.is_change_pass,
        }


class AccountGateway(Protocol):
    """Truy vấn tài khoản cho đăng nhập và đổi mật khẩu."""

    def find_by_email(self, connection: DbConnection, email: str) -> LoginAccount | None: ...

    def find_by_id(self, connection: DbConnection, user_id: str) -> LoginAccount | None: ...

    def set_password(
        self,
        connection: DbConnection,
        *,
        user_id: str,
        password_hash: str,
        is_change_pass: bool,
    ) -> bool: ...
