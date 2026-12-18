"""Chuẩn hóa định danh đăng nhập.

Email được so khớp ở dạng chữ thường, bỏ khoảng trắng hai đầu, đúng quyết
định G3 và mục 5 của contracts/interfaces.md. P1-A dùng cùng quy tắc khi
lưu email duy nhất.
"""

from __future__ import annotations


def normalize_email(value: str) -> str:
    """Trả email đã bỏ khoảng trắng hai đầu và chuyển về chữ thường."""
    return value.strip().lower()
