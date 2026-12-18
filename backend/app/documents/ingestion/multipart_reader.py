"""Đọc multipart/form-data theo luồng, chặn quá 30 MB trước khi lưu thêm.

Tệp ghi thẳng vào thư mục tạm riêng (settings.temp_dir), không nằm trong
thư mục được mount. Quá giới hạn thì dừng đọc, xóa tệp tạm và ném
UploadRejected(413). Tên tệp của client chỉ để hiển thị và kiểm phần mở rộng,
không bao giờ dùng làm đường dẫn lưu.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import IO
from uuid import uuid4

from fastapi import Request
from python_multipart.multipart import MultipartParser, parse_options_header

from app.core.errors import ApiError
from app.documents.ingestion.models import MAX_FILE_BYTES, UploadedForm

MAX_FIELD_BYTES = 64 * 1024
MAX_FIELDS = 32
BODY_OVERHEAD_BYTES = 1024 * 1024

TOO_LARGE_MESSAGE = "Tệp vượt giới hạn 30 MB."
INVALID_MESSAGE = "Tệp hỏng, không trích xuất được văn bản hoặc metadata không hợp lệ."


def too_large() -> ApiError:
    return ApiError(413, "file_too_large", TOO_LARGE_MESSAGE)


def invalid_upload() -> ApiError:
    return ApiError(422, "invalid_input", INVALID_MESSAGE)


class _State:
    def __init__(self, temp_dir: Path, max_file_bytes: int) -> None:
        self.temp_dir = temp_dir
        self.max_file_bytes = max_file_bytes
        self.fields: dict[str, str] = {}
        self.file_path: Path | None = None
        self.filename: str | None = None
        self.content_type: str | None = None
        self.size = 0
        self.hasher = hashlib.sha256()
        self.file_done = False
        self._headers: dict[bytes, bytes] = {}
        self._field_name = b""
        self._header_name = b""
        self._header_value = b""
        self._part_name = ""
        self._part_filename: str | None = None
        self._buffer = bytearray()
        self._file: IO[bytes] | None = None
        self._is_file = False

    def on_part_begin(self) -> None:
        self._headers = {}
        self._header_name = b""
        self._header_value = b""
        self._buffer = bytearray()
        self._is_file = False

    def on_header_field(self, data: bytes, start: int, end: int) -> None:
        self._header_name += data[start:end]

    def on_header_value(self, data: bytes, start: int, end: int) -> None:
        self._header_value += data[start:end]

    def on_header_end(self) -> None:
        self._headers[self._header_name.lower()] = self._header_value
        self._header_name = b""
        self._header_value = b""

    def on_headers_finished(self) -> None:
        disposition = self._headers.get(b"content-disposition")
        if disposition is None:
            raise invalid_upload()
        _, params = parse_options_header(disposition)
        self._part_name = params.get(b"name", b"").decode("utf-8", "replace")
        raw_filename = params.get(b"filename")
        self._part_filename = (
            None if raw_filename is None else raw_filename.decode("utf-8", "replace")
        )
        if self._part_filename is None:
            if len(self.fields) >= MAX_FIELDS:
                raise invalid_upload()
            return
        if self._part_name != "file" or self.file_done:
            raise invalid_upload()
        self._is_file = True
        self.filename = self._part_filename
        content_type = self._headers.get(b"content-type")
        self.content_type = None if content_type is None else content_type.decode("latin-1")
        self.file_path = self.temp_dir / f"upload-{uuid4().hex}.part"
        self._file = self.file_path.open("wb")

    def on_part_data(self, data: bytes, start: int, end: int) -> None:
        chunk = data[start:end]
        if self._is_file:
            self.size += len(chunk)
            if self.size > self.max_file_bytes:
                raise too_large()
            assert self._file is not None
            self._file.write(chunk)
            self.hasher.update(chunk)
            return
        self._buffer += chunk
        if len(self._buffer) > MAX_FIELD_BYTES:
            raise invalid_upload()

    def on_part_end(self) -> None:
        if self._is_file:
            assert self._file is not None
            self._file.close()
            self._file = None
            self.file_done = True
            return
        try:
            self.fields[self._part_name] = self._buffer.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise invalid_upload() from exc

    def abort(self) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None
        if self.file_path is not None:
            self.file_path.unlink(missing_ok=True)


async def read_upload(
    request: Request,
    temp_dir: Path,
    *,
    max_file_bytes: int = MAX_FILE_BYTES,
) -> UploadedForm:
    """Đọc thân multipart. Ném ApiError 413/422; không để lại tệp tạm khi lỗi."""
    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit():
        if int(declared) > max_file_bytes + BODY_OVERHEAD_BYTES:
            raise too_large()
    content_type, params = parse_options_header(request.headers.get("content-type"))
    boundary = params.get(b"boundary")
    if content_type != b"multipart/form-data" or not boundary:
        raise invalid_upload()
    state = _State(temp_dir, max_file_bytes)
    parser = MultipartParser(
        boundary,
        {
            "on_part_begin": state.on_part_begin,
            "on_header_field": state.on_header_field,
            "on_header_value": state.on_header_value,
            "on_header_end": state.on_header_end,
            "on_headers_finished": state.on_headers_finished,
            "on_part_data": state.on_part_data,
            "on_part_end": state.on_part_end,
        },
    )
    try:
        async for chunk in request.stream():
            parser.write(chunk)
        parser.finalize()
    except ApiError:
        state.abort()
        raise
    except Exception as exc:
        state.abort()
        raise invalid_upload() from exc
    if not state.file_done and state.file_path is not None:
        state.abort()
        raise invalid_upload()
    digest = f"sha256:{state.hasher.hexdigest()}" if state.file_done else None
    return UploadedForm(
        fields=state.fields,
        file_path=state.file_path,
        filename=state.filename,
        content_type=state.content_type,
        size=state.size,
        sha256=digest,
    )
