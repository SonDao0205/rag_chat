"""Đọc tệp CSV từ multipart mà không cần gói python-multipart.

Gói python-multipart chưa được duyệt cài, nên module này dùng bộ phân tích
MIME của thư viện chuẩn (email.parser) để tách phần tệp. Hàm nhận đúng một
phần tệp tên `file` trong multipart/form-data và trả nội dung nhị phân,
hoặc nhận thẳng body khi client gửi Content-Type text/csv.

Giới hạn kích thước kiểm tra trên toàn body trước khi phân tích. Người ghép
có thể thay bằng UploadFile của FastAPI sau khi gói được duyệt; chữ ký
read_csv_upload giữ nguyên để đổi phần cài đặt.
"""

from __future__ import annotations

from email import policy
from email.parser import BytesParser

from fastapi import Request

MAX_UPLOAD_BYTES = 2 * 1024 * 1024


class UploadError(Exception):
    """Tệp tải lên sai định dạng, thiếu phần file hoặc quá lớn."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


async def read_csv_upload(request: Request) -> bytes:
    content_type = request.headers.get("content-type", "")
    body = await request.body()
    if len(body) > MAX_UPLOAD_BYTES:
        raise UploadError(413, "file_too_large", "Tệp nhập vượt giới hạn kích thước.")

    normalized = content_type.split(";")[0].strip().lower()
    if normalized == "text/csv":
        return body
    if normalized != "multipart/form-data":
        raise UploadError(
            415,
            "unsupported_media_type",
            "Chỉ chấp nhận tệp CSV cho thao tác nhập theo lô.",
        )
    return _extract_file_part(content_type, body)


def _extract_file_part(content_type: str, body: bytes) -> bytes:
    headers = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("latin-1")
    try:
        message = BytesParser(policy=policy.default).parsebytes(headers + body)
    except Exception as exc:  # noqa: BLE001 - mọi lỗi phân tích đều là 422
        raise UploadError(
            422, "invalid_input", "Tệp nhập sai cấu trúc hoặc thiếu cột bắt buộc."
        ) from exc
    if not message.is_multipart():
        raise UploadError(422, "invalid_input", "Tệp nhập sai cấu trúc hoặc thiếu phần file.")
    for part in message.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if name != "file":
            continue
        payload = part.get_payload(decode=True)
        if not isinstance(payload, bytes):
            raise UploadError(422, "invalid_input", "Tệp nhập sai cấu trúc hoặc thiếu phần file.")
        return payload
    raise UploadError(422, "invalid_input", "Tệp nhập sai cấu trúc hoặc thiếu phần file.")
