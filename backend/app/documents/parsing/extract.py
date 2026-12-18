"""Trích xuất văn bản từ PDF có lớp văn bản, DOCX và TXT (P2-B.1, P2-B.2)."""

from __future__ import annotations

import re
from pathlib import Path

from app.documents.parsing.blocks import (
    RawItem,
    RawLine,
    RawTable,
    build_blocks,
    group_pipe_tables,
)
from app.documents.parsing.errors import ParseError
from app.documents.parsing.models import ExtractedDocument, FileFormat
from app.documents.parsing.normalize import normalize_line, normalize_lines
from app.documents.parsing.validation import MAX_UPLOAD_BYTES, validate_file

_PAGE_NUMBER_ONLY = re.compile(r"^(trang\s*)?\d{1,4}(\s*/\s*\d{1,4})?$", re.IGNORECASE)
_NO_TEXT = "Không trích xuất được văn bản từ tệp."


def extract_document(
    path: Path,
    filename: str,
    media_type: str | None = None,
    max_bytes: int = MAX_UPLOAD_BYTES,
) -> ExtractedDocument:
    """Kiểm tra rồi trích xuất tệp thành các khối có vị trí.

    Ném ParseError (413, 415 hoặc 422) cho tệp không đạt. Chỉ tệp trả về được
    chuyển sang bước chia chunk.
    """
    file_format = validate_file(path, filename, media_type, max_bytes)
    if file_format == "pdf":
        return _extract_pdf(path)
    if file_format == "docx":
        return _extract_docx(path)
    return _extract_txt(path)


def _finish(file_format: FileFormat, items: list[RawItem], pages: int | None) -> ExtractedDocument:
    blocks = build_blocks(items)
    if not blocks:
        raise ParseError("invalid_input", _NO_TEXT)
    return ExtractedDocument(file_format=file_format, blocks=blocks, page_count=pages)


def _extract_txt(path: Path) -> ExtractedDocument:
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ParseError("invalid_input", "TXT phải mã hóa UTF-8.") from None
    lines = [RawLine(line) for line in normalize_lines(text)]
    return _finish("txt", group_pipe_tables(lines), None)


def _extract_pdf(path: Path) -> ExtractedDocument:
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            raise ParseError("invalid_input", "PDF có mật khẩu, không đọc được.")
        lines: list[RawLine] = []
        page_count = len(reader.pages)
        for number, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            for line in normalize_lines(text):
                if line and _PAGE_NUMBER_ONLY.match(line):
                    continue
                lines.append(RawLine(line, number))
    except ParseError:
        raise
    except (PyPdfError, ValueError, KeyError, OSError, RecursionError, TypeError, IndexError):
        raise ParseError("invalid_input", "Tệp PDF hỏng hoặc không đọc được.") from None
    if not any(line.text for line in lines):
        raise ParseError("invalid_input", "PDF không có lớp văn bản (có thể là bản scan).")
    return _finish("pdf", group_pipe_tables(lines), page_count)


def _extract_docx(path: Path) -> ExtractedDocument:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    try:
        document = Document(str(path))
        items: list[RawItem] = []
        for child in document.element.body.iterchildren():
            tag = child.tag.rsplit("}", 1)[-1]
            if tag == "p":
                paragraph = Paragraph(child, document)
                items.append(RawLine(normalize_line(paragraph.text)))
            elif tag == "tbl":
                table = Table(child, document)
                rows = tuple(
                    tuple(normalize_line(cell.text) for cell in row.cells) for row in table.rows
                )
                if len(rows) >= 2:
                    items.append(RawTable(rows))
                else:
                    items.extend(RawLine(" | ".join(row)) for row in rows)
    except Exception:  # noqa: BLE001 - python-docx ném nhiều loại lỗi khác nhau với tệp hỏng
        raise ParseError("invalid_input", "Tệp DOCX hỏng hoặc không đọc được.") from None
    return _finish("docx", items, None)
