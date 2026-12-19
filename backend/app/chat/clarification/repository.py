"""Truy vấn bảng chat_clarifications trên kết nối của request."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import uuid4

from psycopg import Connection
from psycopg.rows import class_row

_COLUMNS = (
    "clarification_id, user_id, session_id, question, field, expires_at, "
    "locked_at, locked_by, created_at, consumed_at"
)


@dataclass(frozen=True)
class ClarificationRecord:
    clarification_id: str
    user_id: str
    session_id: str | None
    question: str
    field: str
    expires_at: datetime
    locked_at: datetime | None
    locked_by: str | None
    created_at: datetime
    consumed_at: datetime | None


class ClarificationRepository:
    def __init__(self, connection: Connection[Any]) -> None:
        self._connection = connection

    @staticmethod
    def next_id() -> str:
        return f"cl_{uuid4().hex}"

    def insert(
        self,
        *,
        clarification_id: str,
        user_id: str,
        session_id: str | None,
        question: str,
        field: str,
        ttl_minutes: int,
    ) -> ClarificationRecord:
        return self._one(
            f"""
            INSERT INTO chat_clarifications
                (clarification_id, user_id, session_id, question, field, expires_at)
            VALUES (%s, %s, %s, %s, %s, now() + make_interval(mins => %s))
            RETURNING {_COLUMNS}
            """,
            (clarification_id, user_id, session_id, question, field, ttl_minutes),
        )

    def claim(
        self, clarification_id: str, user_id: str, locked_by: str
    ) -> ClarificationRecord | None:
        """Khóa nguyên tử; None nếu không khóa được (xem `find` để biết lý do)."""
        return self._maybe(
            f"""
            UPDATE chat_clarifications
               SET locked_at = now(), locked_by = %s
             WHERE clarification_id = %s AND user_id = %s
               AND expires_at > now() AND consumed_at IS NULL AND locked_at IS NULL
            RETURNING {_COLUMNS}
            """,
            (locked_by, clarification_id, user_id),
        )

    def find_live(self, clarification_id: str, user_id: str) -> ClarificationRecord | None:
        """Mã còn hạn, chưa dùng, thuộc user (có thể đang bị khóa)."""
        return self._maybe(
            f"""
            SELECT {_COLUMNS} FROM chat_clarifications
             WHERE clarification_id = %s AND user_id = %s
               AND expires_at > now() AND consumed_at IS NULL
            """,
            (clarification_id, user_id),
        )

    def consume(self, clarification_id: str, user_id: str, locked_by: str | None) -> bool:
        """Đặt consumed_at khi chủ khóa đúng là `locked_by`; trả True nếu có hàng đổi."""
        cursor = self._connection.execute(
            """
            UPDATE chat_clarifications SET consumed_at = now()
             WHERE clarification_id = %s AND user_id = %s
               AND consumed_at IS NULL AND locked_by IS NOT DISTINCT FROM %s
            """,
            (clarification_id, user_id, locked_by),
        )
        return cursor.rowcount == 1

    def release(self, clarification_id: str, user_id: str, locked_by: str) -> bool:
        cursor = self._connection.execute(
            """
            UPDATE chat_clarifications SET locked_at = NULL, locked_by = NULL
             WHERE clarification_id = %s AND user_id = %s
               AND consumed_at IS NULL AND locked_by = %s
            """,
            (clarification_id, user_id, locked_by),
        )
        return cursor.rowcount == 1

    def delete_expired(self) -> int:
        cursor = self._connection.execute(
            "DELETE FROM chat_clarifications WHERE expires_at <= now() OR consumed_at IS NOT NULL"
        )
        return cursor.rowcount

    def _one(self, sql: str, params: tuple[Any, ...]) -> ClarificationRecord:
        record = self._maybe(sql, params)
        assert record is not None
        return record

    def _maybe(self, sql: str, params: tuple[Any, ...]) -> ClarificationRecord | None:
        with self._connection.cursor(row_factory=class_row(ClarificationRecord)) as cursor:
            cursor.execute(sql, params)
            return cursor.fetchone()
