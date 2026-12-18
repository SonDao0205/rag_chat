"""Chính sách mật khẩu mới theo đề xuất đã duyệt ở hợp đồng.

Mật khẩu tối thiểu 10 ký tự, tối đa 128 ký tự và không chỉ gồm khoảng
trắng. Việc băm và so khớp mật khẩu thuộc app.auth.crypto, chờ duyệt bcrypt.
"""

from __future__ import annotations

from typing import Final

from app.core.errors import ApiError

MIN_PASSWORD_LENGTH: Final = 10
MAX_PASSWORD_LENGTH: Final = 128


def _invalid_new_password() -> ApiError:
    return ApiError(422, "invalid_input", "Mật khẩu mới không hợp lệ.")


def validate_new_password(password: str) -> None:
    """Kiểm tra mật khẩu mới, ném 422 invalid_input khi không đạt."""
    if len(password) < MIN_PASSWORD_LENGTH or len(password) > MAX_PASSWORD_LENGTH:
        raise _invalid_new_password()
    if not password.strip():
        raise _invalid_new_password()
