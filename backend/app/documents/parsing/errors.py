"""Lỗi của bước kiểm tra và trích xuất tệp, ánh xạ sang mã lỗi của hợp đồng documents.upload."""

from __future__ import annotations

from typing import Final, Literal

ParseErrorCode = Literal["file_too_large", "unsupported_media_type", "invalid_input"]

HTTP_STATUS: Final[dict[ParseErrorCode, int]] = {
    "file_too_large": 413,
    "unsupported_media_type": 415,
    "invalid_input": 422,
}


class ParseError(Exception):
    """Tệp bị từ chối trước khi lập chỉ mục.

    `code` trùng mã lỗi HTTP của hợp đồng upload, `message` là thông báo rút gọn
    an toàn để trả cho client (không chứa đường dẫn hay stack trace).
    """

    def __init__(self, code: ParseErrorCode, message: str) -> None:
        super().__init__(message)
        self.code: ParseErrorCode = code
        self.message = message

    @property
    def http_status(self) -> int:
        return HTTP_STATUS[self.code]
