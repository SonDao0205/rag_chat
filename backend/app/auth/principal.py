"""Chủ thể đăng nhập do gói auth trả cho router và module sau.

Principal của core/context.py chỉ có user_id, role và cohorts. Phase 01
cần thêm cờ is_change_pass và session_id để chặn API bảo vệ và thu hồi
phiên. AuthPrincipal giữ các trường đó, có hàm chuyển sang Principal của
core để module P2, P3 dùng chung kiểu cũ khi cần.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.core.context import Principal


@dataclass(frozen=True)
class AuthPrincipal:
    """Tài khoản đang đăng nhập kèm phiên hiện hành."""

    user_id: str
    role: str
    is_change_pass: bool
    cohort: str | None
    session_id: str

    def to_core_principal(self) -> Principal:
        """Đổi sang Principal của core, cohorts lấy từ khóa tuyển sinh."""
        cohorts = (self.cohort,) if self.cohort else ()
        return Principal(user_id=self.user_id, role=self.role, cohorts=cohorts)
