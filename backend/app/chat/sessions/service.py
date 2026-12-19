"""Nghiệp vụ lịch sử phiên: ghi lượt hỏi đáp, liệt kê, mở lại và dọn quá hạn."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.chat.ids import new_id
from app.chat.ports import SourceAccess
from app.chat.sessions import repository
from app.core.db import DbConnection
from app.core.errors import ApiError
from app.core.timestamps import format_iso_utc

TITLE_MAX = 80
Q_MAX = 100
SESSION_NOT_FOUND = "Không tìm thấy phiên hỏi đáp thuộc tài khoản này."
Q_TOO_LONG = "Tham số q vượt giới hạn độ dài."

_SPACES = re.compile(r"\s+")


def make_title(question: str) -> str:
    """Tên phiên từ câu hỏi đầu (đã lọc PII), gọn khoảng trắng và cắt độ dài."""
    text = _SPACES.sub(" ", question).strip()
    return text if len(text) <= TITLE_MAX else text[: TITLE_MAX - 1].rstrip() + "…"


def session_not_found() -> ApiError:
    return ApiError(404, "session_not_found", SESSION_NOT_FOUND)


@dataclass(frozen=True)
class AssistantRecord:
    """Phản hồi cuối của một lượt: answered, refused hoặc clarification_required."""

    status: str
    content: str
    answer_id: str | None = None
    citations: list[dict[str, Any]] | None = None
    model: str | None = None


class SessionService:
    def __init__(self, *, source_access: SourceAccess, retention_days: int) -> None:
        self._source_access = source_access
        self._retention_days = retention_days

    def ensure_owned(self, connection: DbConnection, *, user_id: str, session_id: str) -> None:
        if not repository.session_owned(connection, user_id=user_id, session_id=session_id):
            raise session_not_found()

    def record_turn(
        self,
        connection: DbConnection,
        *,
        user_id: str,
        session_id: str,
        question: str,
        assistant: AssistantRecord,
        now: datetime,
    ) -> None:
        """Ghi câu hỏi đã lọc PII và phản hồi cuối trong một giao dịch.

        Tạo phiên khi session_id chưa tồn tại, tên lấy từ chính câu hỏi này.
        """
        if not repository.session_owned(connection, user_id=user_id, session_id=session_id):
            repository.insert_session(
                connection,
                session_id=session_id,
                user_id=user_id,
                title=make_title(question),
                now=now,
            )
        else:
            repository.touch_session(connection, session_id=session_id, now=now)
        repository.insert_message(
            connection,
            message_id=new_id("msg"),
            session_id=session_id,
            role="user",
            status=None,
            content=question,
            answer_id=None,
            citations=None,
            model=None,
            now=now,
        )
        repository.insert_message(
            connection,
            message_id=new_id("msg"),
            session_id=session_id,
            role="assistant",
            status=assistant.status,
            content=assistant.content,
            answer_id=assistant.answer_id,
            citations=assistant.citations,
            model=assistant.model,
            now=now,
        )

    def list_sessions(
        self, connection: DbConnection, *, user_id: str, query: str | None
    ) -> dict[str, Any]:
        needle = query.strip() if query is not None else None
        if needle is not None and len(needle) > Q_MAX:
            raise ApiError(422, "invalid_input", Q_TOO_LONG)
        items, total = repository.list_sessions(connection, user_id=user_id, query=needle or None)
        return {
            "items": [
                {
                    "session_id": item.session_id,
                    "title": item.title,
                    "message_count": item.message_count,
                    "created_at": format_iso_utc(item.created_at),
                    "updated_at": format_iso_utc(item.updated_at),
                }
                for item in items
            ],
            "total": total,
        }

    def get_session(
        self, connection: DbConnection, *, user_id: str, role: str, session_id: str
    ) -> dict[str, Any]:
        found = repository.get_session(connection, user_id=user_id, session_id=session_id)
        if found is None:
            raise session_not_found()
        session, rows = found
        messages: list[dict[str, Any]] = []
        for row in rows:
            created = format_iso_utc(row.created_at)
            if row.role == "user":
                messages.append(
                    {
                        "message_id": row.message_id,
                        "role": "user",
                        "question": row.content,
                        "created_at": created,
                    }
                )
            elif row.status == "answered":
                messages.append(
                    {
                        "message_id": row.message_id,
                        "role": "assistant",
                        "status": "answered",
                        "answer_id": row.answer_id,
                        "answer": row.content,
                        "citations": self._visible_citations(connection, row.citations or [], role),
                        "created_at": created,
                    }
                )
            else:
                messages.append(
                    {
                        "message_id": row.message_id,
                        "role": "assistant",
                        "status": row.status,
                        "message": row.content,
                        "created_at": created,
                    }
                )
        return {
            "session_id": session.session_id,
            "title": session.title,
            "created_at": format_iso_utc(session.created_at),
            "updated_at": format_iso_utc(session.updated_at),
            "messages": messages,
        }

    def _visible_citations(
        self, connection: DbConnection, citations: list[dict[str, Any]], role: str
    ) -> list[dict[str, Any]]:
        """Bỏ file_url của trích dẫn mà role hiện tại không còn quyền mở."""
        visible: list[dict[str, Any]] = []
        for citation in citations:
            file_url = citation.get("file_url")
            if isinstance(file_url, str) and not self._source_access.can_open(
                connection, file_url, role
            ):
                citation = {key: value for key, value in citation.items() if key != "file_url"}
            visible.append(citation)
        return visible

    def purge_expired(self, connection: DbConnection, now: datetime) -> int:
        """Xóa phiên quá hạn lưu. Người ghép gọi định kỳ."""
        return repository.purge_expired(connection, now=now, retention_days=self._retention_days)
