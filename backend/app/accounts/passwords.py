"""Băm mật khẩu bằng bcrypt, chính sách mật khẩu tạm và sinh mật khẩu tạm.

bcrypt chỉ xét 72 byte đầu và bản 5.x từ chối chuỗi dài hơn, nên băm và so
khớp cùng cắt về 72 byte để hash cũ và mới luôn khớp nhau.
"""

from __future__ import annotations

import secrets
import string
from typing import Final, Protocol

import bcrypt

MIN_PASSWORD_LENGTH: Final[int] = 10
TEMP_PASSWORD_LENGTH: Final[int] = 12
TEMP_PASSWORD_SYMBOLS: Final[str] = "!@#$%^&*-_"
BCRYPT_MAX_PASSWORD_BYTES: Final[int] = 72


class InvalidPassword(ValueError):
    """Mật khẩu không đạt chính sách tối thiểu."""


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...

    def verify(self, password: str, password_hash: str) -> bool: ...


def _password_bytes(password: str) -> bytes:
    return password.encode("utf-8")[:BCRYPT_MAX_PASSWORD_BYTES]


class BcryptPasswordHasher:
    """Bọc bcrypt với số vòng băm cấu hình được."""

    def __init__(self, rounds: int = 12) -> None:
        self._rounds = rounds

    def hash(self, password: str) -> str:
        hashed = bcrypt.hashpw(_password_bytes(password), bcrypt.gensalt(self._rounds))
        return hashed.decode("ascii")

    def verify(self, password: str, password_hash: str) -> bool:
        try:
            return bcrypt.checkpw(_password_bytes(password), password_hash.encode("ascii"))
        except ValueError:
            return False


def validate_password_policy(password: str) -> str:
    """Trả lại mật khẩu nếu đạt chính sách, ngược lại ném InvalidPassword."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise InvalidPassword(f"Mật khẩu phải có ít nhất {MIN_PASSWORD_LENGTH} ký tự.")
    if password.strip() != password:
        raise InvalidPassword("Mật khẩu không được bắt đầu hoặc kết thúc bằng khoảng trắng.")
    return password


def generate_temp_password() -> str:
    """Sinh mật khẩu tạm ngẫu nhiên, luôn đủ chữ hoa, chữ thường, số và ký hiệu."""
    alphabet = string.ascii_letters + string.digits + TEMP_PASSWORD_SYMBOLS
    required = [
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.digits),
        secrets.choice(TEMP_PASSWORD_SYMBOLS),
    ]
    remaining = [secrets.choice(alphabet) for _ in range(TEMP_PASSWORD_LENGTH - len(required))]
    characters = required + remaining
    # Xáo trộn không dùng random để vị trí ký tự bắt buộc cũng khó đoán.
    for index in range(len(characters) - 1, 0, -1):
        swap_with = secrets.randbelow(index + 1)
        characters[index], characters[swap_with] = characters[swap_with], characters[index]
    return "".join(characters)
