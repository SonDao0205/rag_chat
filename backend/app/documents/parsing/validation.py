"""Kiểm tra giới hạn kích thước, định dạng thực và MIME trước khi trích xuất (P2-B.1)."""

from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Final

from app.documents.parsing.errors import ParseError
from app.documents.parsing.models import FileFormat

MAX_UPLOAD_BYTES: Final[int] = 30 * 1024 * 1024
# Giới hạn tài nguyên khi giải nén DOCX (SECURITY.md mục 2).
MAX_DOCX_ENTRIES: Final[int] = 2000
MAX_DOCX_UNCOMPRESSED_BYTES: Final[int] = 200 * 1024 * 1024
MAX_DOCX_RATIO: Final[int] = 200

_EXTENSIONS: Final[dict[str, FileFormat]] = {".pdf": "pdf", ".docx": "docx", ".txt": "txt"}
_MEDIA_TYPES: Final[dict[FileFormat, frozenset[str]]] = {
    "pdf": frozenset({"application/pdf"}),
    "docx": frozenset({"application/vnd.openxmlformats-officedocument.wordprocessingml.document"}),
    "txt": frozenset({"text/plain"}),
}
_UNSUPPORTED = "Chỉ chấp nhận PDF có lớp văn bản, DOCX hoặc TXT."


def validate_file(
    path: Path,
    filename: str,
    media_type: str | None = None,
    max_bytes: int = MAX_UPLOAD_BYTES,
) -> FileFormat:
    """Kiểm tra tệp và trả định dạng thực.

    Ném ParseError: `file_too_large` (413) khi vượt `max_bytes`,
    `unsupported_media_type` (415) khi đuôi, MIME hoặc nội dung không phải
    PDF/DOCX/TXT, `invalid_input` (422) khi tệp rỗng hoặc hỏng.
    """
    size = path.stat().st_size
    if size > max_bytes:
        raise ParseError("file_too_large", "Tệp vượt giới hạn 30 MB.")

    file_format = _EXTENSIONS.get(Path(filename).suffix.lower())
    if file_format is None:
        raise ParseError("unsupported_media_type", _UNSUPPORTED)
    if media_type is not None:
        declared = media_type.split(";", 1)[0].strip().lower()
        if declared not in _MEDIA_TYPES[file_format]:
            raise ParseError("unsupported_media_type", _UNSUPPORTED)
    if size == 0:
        raise ParseError("invalid_input", "Tệp rỗng.")

    with path.open("rb") as handle:
        head = handle.read(8192)
    is_pdf = head.startswith(b"%PDF-")
    is_zip = head.startswith(b"PK\x03\x04")
    if file_format == "pdf" and not is_pdf:
        raise ParseError("unsupported_media_type", _UNSUPPORTED)
    if file_format == "docx":
        if not is_zip:
            raise ParseError("unsupported_media_type", _UNSUPPORTED)
        _check_docx_archive(path)
    if file_format == "txt" and (is_pdf or is_zip or b"\x00" in head):
        raise ParseError("unsupported_media_type", _UNSUPPORTED)
    return file_format


def _check_docx_archive(path: Path) -> None:
    try:
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            names = {info.filename for info in infos}
            if "word/document.xml" not in names:
                raise ParseError("invalid_input", "Tệp DOCX hỏng hoặc không đúng cấu trúc.")
            if len(infos) > MAX_DOCX_ENTRIES:
                raise ParseError("invalid_input", "Tệp DOCX có quá nhiều thành phần.")
            total = sum(info.file_size for info in infos)
            packed = max(sum(info.compress_size for info in infos), 1)
            if total > MAX_DOCX_UNCOMPRESSED_BYTES or total / packed > MAX_DOCX_RATIO:
                raise ParseError("invalid_input", "Tệp DOCX vượt giới hạn giải nén.")
    except zipfile.BadZipFile:
        raise ParseError("invalid_input", "Tệp DOCX hỏng hoặc không đúng cấu trúc.") from None
