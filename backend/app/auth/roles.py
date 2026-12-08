"""Thứ bậc role dùng cho kiểm tra quyền và ngưỡng access_role.

Quyết định G6 chốt student < lecturer < admin. Admin đạt mọi ngưỡng,
giảng viên đạt student và lecturer, sinh viên chỉ đạt student. P2-D và
P3-C dùng cùng hàm so sánh này cho access_role của tài liệu.
"""

from __future__ import annotations

from typing import Final

ROLE_ORDER: Final[tuple[str, ...]] = ("student", "lecturer", "admin")


def is_known_role(role: str) -> bool:
    return role in ROLE_ORDER


def role_rank(role: str) -> int:
    """Trả bậc của role, ném ValueError với role lạ."""
    try:
        return ROLE_ORDER.index(role)
    except ValueError:
        raise ValueError(f"Role không hợp lệ: {role}") from None


def role_at_least(role: str, threshold: str) -> bool:
    """Kiểm tra role đạt ngưỡng tối thiểu theo thứ bậc G6."""
    return role_rank(role) >= role_rank(threshold)
