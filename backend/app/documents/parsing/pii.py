"""Rà nhanh danh sách định danh cá nhân trong văn bản trích xuất (SECURITY.md mục 2)."""

from __future__ import annotations

import re

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"(?<!\d)(?:\+84|0)(?:3|5|7|8|9)\d{8}(?!\d)")
_CCCD = re.compile(r"(?<!\d)\d{12}(?!\d)")

# Ngưỡng định danh khác nhau: vài email/số điện thoại liên hệ là bình thường,
# danh sách người thì có nhiều định danh riêng biệt.
PERSONAL_LIST_THRESHOLD = 5


def count_personal_identifiers(text: str) -> int:
    """Đếm định danh riêng biệt (email, số điện thoại VN, CCCD 12 số)."""
    found: set[str] = set()
    for pattern in (_EMAIL, _PHONE, _CCCD):
        found.update(match.group(0) for match in pattern.finditer(text))
    return len(found)


def looks_like_personal_list(text: str) -> bool:
    return count_personal_identifiers(text) >= PERSONAL_LIST_THRESHOLD
