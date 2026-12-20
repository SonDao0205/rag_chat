"""Truy vấn chat_sessions và chat_messages. Chỉ SQL, không nghiệp vụ."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from psycopg.types.json import Jsonb

from app.core.db import DbConnection

LIST_LIMIT = 200


@dataclass(frozen=True)
class SessionRow:
    session_id: str
    title: str
    message_count: int
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class MessageRow:
    message_id: str
    role: str
    status: str | None
    content: str
    answer_id: str | None
    citations: list[dict[str, Any]] | None
    created_at: datetime


def escape_like(text: str) -> str:
    """Escape ký tự đặc biệt của LIKE để q được hiểu theo nghĩa đen."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def session_owned(connection: DbConnection, *, user_id: str, session_id: str) -> bool:
    row = connection.execute(
        "SELECT 1 FROM chat_sessions WHERE session_id = %s AND user_id = %s",
        (session_id, user_id),
    ).fetchone()
    return row is not None


def insert_session(
    connection: DbConnection, *, session_id: str, user_id: str, title: str, now: datetime
) -> None:
    connection.execute(
        "INSERT INTO chat_sessions (session_id, user_id, title, created_at, updated_at)"
        " VALUES (%s, %s, %s, %s, %s)",
        (session_id, user_id, title, now, now),
    )


def touch_session(connection: DbConnection, *, session_id: str, now: datetime) -> None:
    connection.execute(
        "UPDATE chat_sessions SET updated_at = %s WHERE session_id = %s", (now, session_id)
    )


def insert_message(
    connection: DbConnection,
    *,
    message_id: str,
    session_id: str,
    role: str,
    status: str | None,
    content: str,
    answer_id: str | None,
    citations: list[dict[str, Any]] | None,
    model: str | None,
    now: datetime,
) -> None:
    connection.execute(
        """
        INSERT INTO chat_messages
            (message_id, session_id, role, status, content, answer_id, citations, model,
             created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            message_id,
            session_id,
            role,
            status,
            content,
            answer_id,
            Jsonb(citations) if citations is not None else None,
            model,
            now,
        ),
    )


def list_sessions(
    connection: DbConnection, *, user_id: str, query: str | None
) -> tuple[list[SessionRow], int]:
    """Phiên của tài khoản, mới nhất trước. Trả (tối đa LIST_LIMIT phiên, tổng số khớp)."""
    pattern = f"%{escape_like(query)}%" if query else None
    where = "s.user_id = %s" + (" AND s.title ILIKE %s ESCAPE '\\'" if pattern else "")
    params: tuple[Any, ...] = (user_id, pattern) if pattern else (user_id,)
    total_row = connection.execute(
        f"SELECT count(*) FROM chat_sessions s WHERE {where}",  # noqa: S608 - where cố định
        params,
    ).fetchone()
    rows = connection.execute(
        f"""
        SELECT s.session_id, s.title, s.created_at, s.updated_at,
               (SELECT count(*) FROM chat_messages m WHERE m.session_id = s.session_id)
        FROM chat_sessions s
        WHERE {where}
        ORDER BY s.updated_at DESC, s.session_id DESC
        LIMIT {LIST_LIMIT}
        """,  # noqa: S608 - where cố định, LIST_LIMIT là hằng số
        params,
    ).fetchall()
    items = [
        SessionRow(
            session_id=row[0],
            title=row[1],
            created_at=row[2],
            updated_at=row[3],
            message_count=int(row[4]),
        )
        for row in rows
    ]
    return items, int(total_row[0]) if total_row else 0


def get_session(
    connection: DbConnection, *, user_id: str, session_id: str
) -> tuple[SessionRow, list[MessageRow]] | None:
    row = connection.execute(
        "SELECT session_id, title, created_at, updated_at FROM chat_sessions"
        " WHERE session_id = %s AND user_id = %s",
        (session_id, user_id),
    ).fetchone()
    if row is None:
        return None
    messages = connection.execute(
        """
        SELECT message_id, role, status, content, answer_id, citations, created_at
        FROM chat_messages WHERE session_id = %s ORDER BY seq
        """,
        (session_id,),
    ).fetchall()
    items = [
        MessageRow(
            message_id=m[0],
            role=m[1],
            status=m[2],
            content=m[3],
            answer_id=m[4],
            citations=m[5],
            created_at=m[6],
        )
        for m in messages
    ]
    session = SessionRow(
        session_id=row[0],
        title=row[1],
        created_at=row[2],
        updated_at=row[3],
        message_count=len(items),
    )
    return session, items


def purge_expired(connection: DbConnection, *, now: datetime, retention_days: int) -> int:
    """Xóa phiên có tin nhắn cuối (updated_at) quá hạn, tin nhắn đi theo. Trả số phiên đã xóa."""
    cutoff = now - timedelta(days=retention_days)
    cursor = connection.execute("DELETE FROM chat_sessions WHERE updated_at < %s", (cutoff,))
    return cursor.rowcount
