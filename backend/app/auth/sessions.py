"""Kho phiên đăng nhập trên PostgreSQL.

Phiên liên kết accounts.user_id dạng text. Bảng chỉ lưu SHA-256 của token
phiên, không lưu token thô hay cookie. Trước khi tạo hoặc thu hồi phiên,
kho khóa hàng accounts bằng SELECT ... FOR UPDATE để loại race với thao
tác cập nhật tài khoản của Admin.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, cast
from uuid import uuid4

from app.auth.tokens import generate_session_token, hash_session_token
from app.core.db import DbConnection
from app.core.timestamps import utc_now

DEFAULT_SESSION_TTL = timedelta(hours=8)


@dataclass(frozen=True)
class SessionRecord:
    """Phiên còn hiệu lực kèm tài khoản sở hữu."""

    session_id: str
    user_id: str
    expires_at: datetime
    role: str
    is_change_pass: bool
    status: str
    email: str
    full_name: str
    cohort: str | None


@dataclass(frozen=True)
class NewSession:
    """Kết quả tạo phiên, token thô chỉ trả một lần cho client."""

    session_id: str
    token: str
    expires_at: datetime


def lock_account(connection: DbConnection, user_id: str) -> None:
    """Khóa hàng accounts để tuần tự hóa tạo và thu hồi phiên."""
    connection.execute(
        "SELECT user_id FROM accounts WHERE user_id = %s FOR UPDATE",
        (user_id,),
    ).fetchone()


def create_session(
    connection: DbConnection,
    *,
    user_id: str,
    ttl: timedelta = DEFAULT_SESSION_TTL,
    user_agent: str | None = None,
) -> NewSession:
    """Tạo phiên mới sau khi khóa hàng tài khoản."""
    lock_account(connection, user_id)
    token = generate_session_token()
    session_id = f"ses_{uuid4().hex}"
    expires_at = utc_now() + ttl
    connection.execute(
        """
        INSERT INTO auth_sessions (session_id, user_id, token_hash, expires_at, user_agent)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (session_id, user_id, hash_session_token(token), expires_at, user_agent),
    )
    return NewSession(session_id=session_id, token=token, expires_at=expires_at)


def find_active_session(connection: DbConnection, token: str) -> SessionRecord | None:
    """Tra phiên còn hiệu lực theo token, trả None nếu thiếu, hết hạn hoặc đã thu hồi."""
    row = connection.execute(
        """
        SELECT s.session_id, s.user_id, s.expires_at,
               a.role, a.is_change_pass, a.status, a.email, a.full_name, a.cohort
        FROM auth_sessions AS s
        JOIN accounts AS a ON a.user_id = s.user_id
        WHERE s.token_hash = %s
          AND s.revoked_at IS NULL
          AND s.expires_at > now()
        """,
        (hash_session_token(token),),
    ).fetchone()
    return _session_record(row)


def find_session_by_id(connection: DbConnection, session_id: str) -> SessionRecord | None:
    """Tra phiên còn hiệu lực theo session_id trong JWT."""
    row = connection.execute(
        """
        SELECT s.session_id, s.user_id, s.expires_at,
               a.role, a.is_change_pass, a.status, a.email, a.full_name, a.cohort
        FROM auth_sessions AS s
        JOIN accounts AS a ON a.user_id = s.user_id
        WHERE s.session_id = %s
          AND s.revoked_at IS NULL
          AND s.expires_at > now()
        """,
        (session_id,),
    ).fetchone()
    return _session_record(row)


def _session_record(row: tuple[Any, ...] | None) -> SessionRecord | None:
    if row is None:
        return None
    return SessionRecord(
        session_id=str(row[0]),
        user_id=str(row[1]),
        expires_at=cast(datetime, row[2]),
        role=str(row[3]),
        is_change_pass=bool(row[4]),
        status=str(row[5]),
        email=str(row[6]),
        full_name=str(row[7]),
        cohort=None if row[8] is None else str(row[8]),
    )


def revoke_session(connection: DbConnection, session_id: str) -> bool:
    """Thu hồi một phiên. Trả True khi phiên đang hoạt động và vừa bị thu hồi."""
    row = connection.execute(
        """
        UPDATE auth_sessions
        SET revoked_at = now()
        WHERE session_id = %s AND revoked_at IS NULL
        RETURNING session_id
        """,
        (session_id,),
    ).fetchone()
    return row is not None


def revoke_session_of_user(connection: DbConnection, *, user_id: str, session_id: str) -> bool:
    """Thu hồi một phiên sau khi khóa hàng accounts của chủ phiên.

    Khóa hàng tài khoản trước khi thu hồi để thao tác đăng xuất không chen
    vào giữa bước cập nhật tài khoản và bước thu hồi toàn bộ phiên của Admin.
    """
    lock_account(connection, user_id)
    return revoke_session(connection, session_id)


def revoke_all_sessions(connection: DbConnection, user_id: str) -> int:
    """Thu hồi mọi phiên của tài khoản sau khi khóa hàng accounts."""
    lock_account(connection, user_id)
    rows = connection.execute(
        """
        UPDATE auth_sessions
        SET revoked_at = now()
        WHERE user_id = %s AND revoked_at IS NULL
        RETURNING session_id
        """,
        (user_id,),
    ).fetchall()
    return len(rows)
