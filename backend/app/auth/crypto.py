"""Biên giao diện cho băm mật khẩu và ký JWT.

PyJWT và bcrypt chưa được người dùng duyệt nên gói này không cài, không
import và không tự viết thuật toán thay thế. Khi được duyệt, người ghép
cài hai thư viện rồi hiện thực PasswordHasher và TokenIssuer, sau đó gán
verifier vào app.state.auth_token_verifier.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

PENDING_DEPENDENCIES: tuple[str, ...] = ("PyJWT", "bcrypt")


class DependencyPendingError(RuntimeError):
    """Được ném khi luồng cần thư viện chưa được duyệt."""

    def __init__(self, dependency: str) -> None:
        super().__init__(
            f"{dependency} chưa được duyệt nên luồng này chưa chạy được. "
            "Không tự viết thuật toán thay thế."
        )


class PasswordHasher(Protocol):
    """Băm và so khớp mật khẩu, hiện thực bằng bcrypt sau khi được duyệt."""

    def hash_password(self, password: str) -> str: ...

    def verify_password(self, password: str, password_hash: str) -> bool: ...


class TokenIssuer(Protocol):
    """Ký access token JWT, hiện thực bằng PyJWT sau khi được duyệt."""

    def issue_access_token(
        self,
        *,
        user_id: str,
        session_id: str,
        role: str,
        is_change_pass: bool,
        expires_at: datetime,
    ) -> str: ...
