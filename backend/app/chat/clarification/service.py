"""Vòng đời mã làm rõ: tạo, khóa, hoàn tất, nhả khóa, cấp mã mới và dọn mã hết hạn.

Mỗi thao tác chạy trong một giao dịch trên kết nối của request. `claim` là một câu UPDATE
nguyên tử nên hai yêu cầu đồng thời cùng một mã chỉ một bên thắng, bên kia nhận 409.
Khóa không tự hết hạn: lượt lỗi phải gọi `release`; nếu tiến trình chết thì mã hết hạn
theo `clarification_ttl_minutes`.
"""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from psycopg import Connection

from app.chat.clarification.errors import ClarificationConflict, ClarificationNotFound
from app.chat.clarification.repository import ClarificationRecord, ClarificationRepository
from app.models import mask_pii

DEFAULT_FIELD = "cohort"


class ClarificationService:
    def __init__(self, *, ttl_minutes: int) -> None:
        self._ttl_minutes = ttl_minutes

    def create(
        self,
        connection: Connection[Any],
        *,
        user_id: str,
        question: str,
        session_id: str | None = None,
        field: str = DEFAULT_FIELD,
    ) -> ClarificationRecord:
        """Lưu câu hỏi mơ hồ (đã che PII) và cấp mã mới."""
        repository = ClarificationRepository(connection)
        with connection.transaction():
            return repository.insert(
                clarification_id=repository.next_id(),
                user_id=user_id,
                session_id=session_id,
                question=mask_pii(question),
                field=field,
                ttl_minutes=self._ttl_minutes,
            )

    def claim(
        self, connection: Connection[Any], clarification_id: str, user_id: str
    ) -> tuple[ClarificationRecord, str]:
        """Khóa mã cho lượt bổ sung; trả bản ghi và token khóa để `complete`/`release`."""
        repository = ClarificationRepository(connection)
        token = uuid4().hex
        with connection.transaction():
            record = repository.claim(clarification_id, user_id, token)
            if record is not None:
                return record, token
            live = repository.find_live(clarification_id, user_id)
        if live is not None:
            raise ClarificationConflict()
        raise ClarificationNotFound()

    def complete(
        self, connection: Connection[Any], clarification_id: str, user_id: str, token: str
    ) -> None:
        """Đánh dấu mã đã dùng sau khi lượt bổ sung xong."""
        with connection.transaction():
            if not ClarificationRepository(connection).consume(clarification_id, user_id, token):
                raise ClarificationNotFound()

    def release(
        self, connection: Connection[Any], clarification_id: str, user_id: str, token: str
    ) -> bool:
        """Nhả khóa khi lượt bổ sung lỗi, cho phép gửi lại; False nếu không còn giữ khóa."""
        with connection.transaction():
            return ClarificationRepository(connection).release(clarification_id, user_id, token)

    def reissue(
        self,
        connection: Connection[Any],
        clarification_id: str,
        user_id: str,
        token: str,
        *,
        question: str,
        session_id: str | None = None,
        field: str = DEFAULT_FIELD,
    ) -> ClarificationRecord:
        """Làm rõ tiếp: kết thúc mã cũ và cấp mã mới trong cùng giao dịch."""
        repository = ClarificationRepository(connection)
        with connection.transaction():
            if not repository.consume(clarification_id, user_id, token):
                raise ClarificationNotFound()
            return repository.insert(
                clarification_id=repository.next_id(),
                user_id=user_id,
                session_id=session_id,
                question=mask_pii(question),
                field=field,
                ttl_minutes=self._ttl_minutes,
            )

    def cleanup_expired(self, connection: Connection[Any]) -> int:
        """Xóa mã hết hạn hoặc đã dùng; trả số hàng đã xóa."""
        with connection.transaction():
            return ClarificationRepository(connection).delete_expired()
