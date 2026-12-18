"""Chuẩn hóa văn bản tiếng Việt: Unicode NFC, bỏ ký tự nhiễu, giữ nguyên số liệu và mã văn bản."""

from __future__ import annotations

import re
import unicodedata

_INVISIBLE = dict.fromkeys(
    [0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF, 0x00AD],
    None,
)
_SPACES = re.compile(r"[ \t\u00a0\u2000-\u200a\u202f\u3000]+")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def normalize_line(line: str) -> str:
    """Chuẩn hóa một dòng: NFC, bỏ ký tự điều khiển/vô hình, gộp khoảng trắng."""
    line = unicodedata.normalize("NFC", line).translate(_INVISIBLE)
    line = _CONTROL.sub("", line)
    return _SPACES.sub(" ", line).strip()


def normalize_lines(text: str) -> list[str]:
    """Tách văn bản thành các dòng đã chuẩn hóa. Dòng rỗng được giữ làm dấu ngắt đoạn."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return [normalize_line(line) for line in text.split("\n")]
