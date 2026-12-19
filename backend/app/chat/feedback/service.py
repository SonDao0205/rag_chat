"""Ghi đánh giá câu trả lời. Chỉ chủ tài khoản của câu trả lời được đánh giá."""

from __future__ import annotations

from typing import Any, Final

from psycopg.types.json import Jsonb

from app.chat.ports import PiiFilter
from app.core.db import DbConnection
from app.core.errors import ApiError

RATINGS: Final = ("helpful", "not_helpful")
REASON_MAX: Final = 500
NOT_FOUND_MESSAGE: Final = "Không tìm thấy câu trả lời thuộc tài khoản này."
INVALID_MESSAGE: Final = "rating hoặc reason không hợp lệ."


class FeedbackService:
    def __init__(self, *, pii: PiiFilter) -> None:
        self._pii = pii

    def save(
        self,
        connection: DbConnection,
        *,
        user_id: str,
        answer_id: str,
        rating: str,
        reason: str | None,
    ) -> None:
        """Upsert đánh giá. 404 khi answer_id không tồn tại hoặc của tài khoản khác."""
        if rating not in RATINGS or (reason is not None and len(reason) > REASON_MAX):
            raise ApiError(422, "invalid_input", INVALID_MESSAGE)
        row = connection.execute(
            """
            SELECT m.citations, m.model
            FROM chat_messages m JOIN chat_sessions s ON s.session_id = m.session_id
            WHERE m.answer_id = %s AND s.user_id = %s
            """,
            (answer_id, user_id),
        ).fetchone()
        if row is None:
            raise ApiError(404, "not_found", NOT_FOUND_MESSAGE)
        citations: list[dict[str, Any]] = row[0] or []
        sources = [
            {key: citation.get(key) for key in ("chunk_id", "doc_id", "version")}
            for citation in citations
        ]
        clean_reason = self._pii.scrub(reason).strip() if reason else None
        connection.execute(
            """
            INSERT INTO chat_feedback (answer_id, user_id, rating, reason, sources, model)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (answer_id) DO UPDATE
                SET rating = EXCLUDED.rating,
                    reason = EXCLUDED.reason,
                    sources = EXCLUDED.sources,
                    model = EXCLUDED.model,
                    updated_at = now()
            """,
            (answer_id, user_id, rating, clean_reason or None, Jsonb(sources), row[1]),
        )
