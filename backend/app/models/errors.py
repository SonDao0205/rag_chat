"""Lỗi của lớp gọi mô hình ngôn ngữ.

Thông điệp ở đây là chuỗi cố định, không chứa khóa API, nội dung yêu cầu hay header.
Nơi gọi (planner, generator, validator) bắt `ModelError` rồi tự quyết định hạ cấp.
"""

from __future__ import annotations


class ModelError(Exception):
    """Gốc chung của mọi lỗi khi gọi mô hình."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class ModelNotConfigured(ModelError):
    """Thiếu địa chỉ máy chủ mô hình, khóa API hoặc tên mô hình của vai trò."""

    def __init__(self, message: str = "Chưa cấu hình mô hình cho vai trò này.") -> None:
        super().__init__(message)


class ModelUnavailable(ModelError):
    """Máy chủ mô hình lỗi mạng, 429, 5xx hoặc từ chối yêu cầu."""

    def __init__(
        self,
        message: str = "Máy chủ mô hình không sẵn sàng.",
        *,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message, status_code=status_code)


class ModelTimeout(ModelError):
    """Máy chủ mô hình không trả lời trong thời gian cho phép."""

    def __init__(self, message: str = "Máy chủ mô hình trả lời quá chậm.") -> None:
        super().__init__(message)


class ModelBadResponse(ModelError):
    """Phản hồi không đúng định dạng: thiếu `choices`, nội dung rỗng, JSON hỏng."""

    def __init__(self, message: str = "Phản hồi của mô hình không hợp lệ.") -> None:
        super().__init__(message)


class ModelDeadlineExceeded(ModelError):
    """Hết ngân sách thời gian của yêu cầu hỏi đáp trước khi gọi xong."""

    def __init__(self, message: str = "Đã hết thời gian xử lý của yêu cầu.") -> None:
        super().__init__(message)
