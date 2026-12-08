"""Bản giả cho hasher và thu hồi phiên, để test không cần bcrypt hay P1-B."""

from __future__ import annotations

from typing import Any

from psycopg import Connection


class FakeHasher:
    """Hasher xác định để so sánh hash trong test."""

    def hash(self, password: str) -> str:
        return f"hash::{password}"

    def verify(self, password: str, password_hash: str) -> bool:
        return password_hash == self.hash(password)


class FakeSessionRevoker:
    """Thu hồi phiên theo số phiên cấu hình sẵn, ghi lại các lần gọi."""

    def __init__(self, sessions_per_user: int = 2) -> None:
        self.sessions_per_user = sessions_per_user
        self.calls: list[str] = []

    def revoke_all(self, connection: Connection[Any], user_id: str) -> int:
        self.calls.append(user_id)
        return self.sessions_per_user
