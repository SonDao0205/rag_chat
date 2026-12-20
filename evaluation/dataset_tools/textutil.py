"""Tiện ích văn bản dùng chung cho công cụ tập dữ liệu (chỉ stdlib)."""

from __future__ import annotations

import re
import unicodedata
import zipfile
from pathlib import Path
from xml.etree import ElementTree

W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_PDF_TEXT_RE = re.compile(rb"\(((?:\\.|[^\\])*?)\)\s*Tj")


def normalize_ws(text: str) -> str:
    """Chuẩn hóa Unicode NFC và gộp mọi khoảng trắng thành một dấu cách."""
    return " ".join(unicodedata.normalize("NFC", text).split())


def _docx_lines(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as archive:
        root = ElementTree.fromstring(archive.read("word/document.xml"))
    body = root.find(f"{W_NS}body")
    lines: list[str] = []
    if body is None:
        return lines
    for block in body:
        if block.tag == f"{W_NS}p":
            lines.append("".join(t.text or "" for t in block.iter(f"{W_NS}t")))
        elif block.tag == f"{W_NS}tbl":
            for row in block.iter(f"{W_NS}tr"):
                cells = [
                    "".join(t.text or "" for t in cell.iter(f"{W_NS}t"))
                    for cell in row.findall(f"{W_NS}tc")
                ]
                lines.append(" | ".join(cells))
    return lines


def _pdf_lines(path: Path) -> list[str]:
    """Đọc PDF văn bản đơn giản (nội dung không nén, một lệnh Tj mỗi dòng)."""
    data = path.read_bytes()
    lines: list[str] = []
    for match in _PDF_TEXT_RE.finditer(data):
        raw = match.group(1).replace(b"\\(", b"(").replace(b"\\)", b")").replace(b"\\\\", b"\\")
        lines.append(raw.decode("latin-1"))
    return lines


def file_lines(path: Path) -> list[str]:
    """Trả các dòng văn bản của tệp nguồn (TXT, DOCX hoặc PDF văn bản đơn giản)."""
    suffix = path.suffix.lower()
    if suffix == ".txt":
        return path.read_text(encoding="utf-8").splitlines()
    if suffix == ".docx":
        return _docx_lines(path)
    if suffix == ".pdf":
        return _pdf_lines(path)
    raise ValueError(f"định dạng không hỗ trợ: {suffix}")


def file_text(path: Path) -> str:
    """Văn bản đã chuẩn hóa khoảng trắng của tệp nguồn."""
    return normalize_ws("\n".join(file_lines(path)))
