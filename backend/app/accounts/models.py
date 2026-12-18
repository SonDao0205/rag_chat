"""Kiểu dữ liệu tài khoản dùng chung trong module accounts.

Role theo G6 với thứ bậc student < lecturer < admin. Email luôn ở dạng
chuẩn hóa (chữ thường, không khoảng trắng đầu cuối) trước khi so sánh,
lưu hoặc trả ra API.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any, Final


class Role(StrEnum):
    STUDENT = "student"
    LECTURER = "lecturer"
    ADMIN = "admin"


class Status(StrEnum):
    ACTIVE = "active"
    LOCKED = "locked"


ROLE_RANK: Final[dict[Role, int]] = {
    Role.STUDENT: 0,
    Role.LECTURER: 1,
    Role.ADMIN: 2,
}


def normalize_email(value: str) -> str:
    """Chuẩn hóa email về chữ thường và bỏ khoảng trắng hai đầu."""
    return value.strip().lower()


def role_meets(role: str, threshold: str) -> bool:
    """True khi role đạt hoặc vượt ngưỡng theo thứ bậc student < lecturer < admin.

    Dùng cho kiểm tra quyền tài liệu, cờ context và quyền admin ở các phase
    sau. Giá trị lạ trả False thay vì đoán thứ hạng.
    """
    try:
        current = ROLE_RANK[Role(role)]
        required = ROLE_RANK[Role(threshold)]
    except ValueError:
        return False
    return current >= required


def parse_role(value: str) -> Role:
    try:
        return Role(value)
    except ValueError as exc:
        raise ValueError(f"Role không hợp lệ: {value!r}") from exc


@dataclass(frozen=True)
class Account:
    """Một bản ghi accounts. password_hash không được trả ra API."""

    user_id: str
    email: str
    full_name: str
    role: Role
    cohort: str | None
    status: Status
    is_change_pass: bool
    password_hash: str
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_row(cls, row: Mapping[str, Any]) -> Account:
        return cls(
            user_id=str(row["user_id"]),
            email=str(row["email"]),
            full_name=str(row["full_name"]),
            role=Role(str(row["role"])),
            cohort=None if row["cohort"] is None else str(row["cohort"]),
            status=Status(str(row["status"])),
            is_change_pass=bool(row["is_change_pass"]),
            password_hash=str(row["password_hash"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def to_public_dict(self) -> dict[str, object]:
        """Phản hồi tài khoản theo hợp đồng auth.users_list / users_create."""
        return {
            "user_id": self.user_id,
            "email": self.email,
            "full_name": self.full_name,
            "role": self.role.value,
            "cohort": self.cohort,
            "status": self.status.value,
            "is_change_pass": self.is_change_pass,
        }


@dataclass(frozen=True)
class AccountCounts:
    """Số tài khoản tính trực tiếp, bàn giao cho P1-D (admin.stats)."""

    total: int
    by_role: dict[str, int]
    by_status: dict[str, int]

    def to_public_dict(self) -> dict[str, object]:
        return {
            "total": self.total,
            "by_status": dict(self.by_status),
            "by_role": dict(self.by_role),
        }
