"""Lỗi của mã làm rõ; thông điệp theo contracts/chat/continue.json."""

from __future__ import annotations

from app.core.errors import ApiError


class ClarificationNotFound(ApiError):
    """Mã không tồn tại, đã dùng, đã hết hạn hoặc thuộc tài khoản khác (cố ý không phân biệt)."""

    def __init__(self) -> None:
        super().__init__(
            404,
            "clarification_not_found",
            "Mã làm rõ không tồn tại, đã dùng, đã hết hạn hoặc thuộc tài khoản khác.",
        )


class ClarificationConflict(ApiError):
    """Mã đang được một yêu cầu khác xử lý."""

    def __init__(self) -> None:
        super().__init__(409, "clarification_conflict", "Mã làm rõ đang được xử lý.")
