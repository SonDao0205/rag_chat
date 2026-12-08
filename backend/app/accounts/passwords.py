"""Băm mật khẩu, chính sách mật khẩu tạm và sinh mật khẩu tạm.

Giai đoạn 01 chốt bcrypt theo docs/SECURITY.md nhưng gói `bcrypt` chưa
được duyệt cài trong lượt này. Vì vậy BcryptPasswordHasher chỉ import
bcrypt khi thực sự băm hoặc kiểm tra, và báo PasswordHasherUnavailable
với thông báo an toàn khi gói còn thiếu. Phần còn lại (sinh mật khẩu,
kiểm tra độ mạnh) không phụ thuộc gói ngoài.
"""

from __future__ import annotations

import importlib
import secrets
import string
from typing import Final, Protocol, cast

MIN_PASSWORD_LENGTH: Final[int] = 10
TEMP_PASSWORD_LENGTH: Final[int] = 12
TEMP_PASSWORD_SYMBOLS: Final[str] = "!@#$%^&*-_"


class PasswordHasherUnavailable(RuntimeError):
    """Thiếu gói băm mật khẩu đã duyệt (bcrypt) nên chưa thể băm."""


class InvalidPassword(ValueError):
    """Mật khẩu không đạt chính sách tối thiểu."""


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...

    def verify(self, password: str, password_hash: str) -> bool: ...


class _BcryptModule(Protocol):
    """Phần API của gói bcrypt mà module này dùng.

    Khai báo tại đây để mypy kiểm tra được mà không cần stub của gói chưa
    được duyệt cài.
    """

    def hashpw(self, password: bytes, salt: bytes) -> bytes: ...

    def gensalt(self, rounds: int = ...) -> bytes: ...

    def checkpw(self, password: bytes, hashed_password: bytes) -> bool: ...


class BcryptPasswordHasher:
    """Bọc bcrypt. Import lười để module vẫn nạp được khi gói chưa cài."""

    def __init__(self, rounds: int = 12) -> None:
        self._rounds = rounds

    @staticmethod
    def _module() -> _BcryptModule:
        try:
            module = importlib.import_module("bcrypt")
        except ModuleNotFoundError as exc:
            raise PasswordHasherUnavailable(
                "Chưa cài gói bcrypt đã duyệt nên chưa băm được mật khẩu tạm."
            ) from exc
        return cast(_BcryptModule, module)

    def hash(self, password: str) -> str:
        bcrypt = self._module()
        hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(self._rounds))
        return hashed.decode("ascii")

    def verify(self, password: str, password_hash: str) -> bool:
        bcrypt = self._module()
        try:
            return bool(bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii")))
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
