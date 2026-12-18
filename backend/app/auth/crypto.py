"""Băm mật khẩu bằng bcrypt và ký, xác minh access token JWT bằng PyJWT.

Access token dùng HS256 với khóa AUTH_JWT_SECRET. Token mang sub (user_id),
sid (session_id), role, icp (is_change_pass), iat và exp. Quyền thật vẫn
đọc lại từ phiên và tài khoản trong PostgreSQL ở mỗi request.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final, Protocol

import jwt

from app.accounts.passwords import BcryptPasswordHasher as _AccountsBcryptHasher
from app.auth.dependencies import TokenClaims, unauthenticated

JWT_ALGORITHM: Final = "HS256"
MIN_SECRET_LENGTH: Final = 32


class PasswordHasher(Protocol):
    """Băm và so khớp mật khẩu."""

    def hash_password(self, password: str) -> str: ...

    def verify_password(self, password: str, password_hash: str) -> bool: ...


class TokenIssuer(Protocol):
    """Ký access token JWT."""

    def issue_access_token(
        self,
        *,
        user_id: str,
        session_id: str,
        role: str,
        is_change_pass: bool,
        expires_at: datetime,
    ) -> str: ...


class BcryptPasswordHasher:
    """PasswordHasher dùng chung cách băm với module tài khoản."""

    def __init__(self, rounds: int = 12) -> None:
        self._hasher = _AccountsBcryptHasher(rounds)

    def hash_password(self, password: str) -> str:
        return self._hasher.hash(password)

    def verify_password(self, password: str, password_hash: str) -> bool:
        return self._hasher.verify(password, password_hash)


class JwtCodec:
    """Ký access token và xác minh chữ ký cùng hạn bằng một khóa HS256."""

    def __init__(self, secret: str) -> None:
        if len(secret) < MIN_SECRET_LENGTH:
            raise ValueError(f"Khóa JWT phải có ít nhất {MIN_SECRET_LENGTH} ký tự.")
        self._secret = secret

    def issue_access_token(
        self,
        *,
        user_id: str,
        session_id: str,
        role: str,
        is_change_pass: bool,
        expires_at: datetime,
    ) -> str:
        claims = {
            "sub": user_id,
            "sid": session_id,
            "role": role,
            "icp": is_change_pass,
            "iat": datetime.now(UTC),
            "exp": expires_at,
        }
        return jwt.encode(claims, self._secret, algorithm=JWT_ALGORITHM)

    def verify(self, token: str) -> TokenClaims:
        """Trả claim hợp lệ. Sai chữ ký, thiếu claim hoặc hết hạn đều là 401."""
        try:
            payload = jwt.decode(
                token,
                self._secret,
                algorithms=[JWT_ALGORITHM],
                options={"require": ["exp", "sub", "sid"]},
            )
        except jwt.InvalidTokenError as exc:
            raise unauthenticated() from exc
        return TokenClaims(
            user_id=str(payload["sub"]),
            session_id=str(payload["sid"]),
            expires_at=datetime.fromtimestamp(int(payload["exp"]), tz=UTC),
        )
