"""Sinh và băm token phiên dạng opaque cho cookie uploads_session.

Token là chuỗi ngẫu nhiên đủ dài do secrets tạo, không phải mật khẩu và
không phải JWT. Kho phiên chỉ lưu SHA-256 của token để tra cứu, không lưu
token thô hay giá trị cookie. Băm SHA-256 ở đây là khóa tra cứu cho một
chuỗi ngẫu nhiên mật độ cao, không thay thế bcrypt cho mật khẩu.
"""

from __future__ import annotations

import secrets
from hashlib import sha256
from typing import Final

SESSION_TOKEN_BYTES: Final = 32


def generate_session_token() -> str:
    """Tạo token phiên ngẫu nhiên, đủ entropy cho cookie HttpOnly."""
    return secrets.token_urlsafe(SESSION_TOKEN_BYTES)


def hash_session_token(token: str) -> str:
    """Trả digest SHA-256 dạng hex của token phiên."""
    return sha256(token.encode("utf-8")).hexdigest()
