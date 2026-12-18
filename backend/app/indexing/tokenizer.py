"""Tokenizer BM25 dùng chung cho nạp và tìm.

Chuẩn hóa NFC và chữ thường, giữ dấu tiếng Việt. Số hiệu có ký tự phân cách như
`123/QĐ-HV` hoặc `21/2021/TT-BGDĐT` được giữ thành một token trước khi tách phần còn lại.
Số có dấu phân cách nghìn hoặc thập phân (`1.200.000`, `2,00`) cũng giữ trọn.
"""

from __future__ import annotations

import re
import unicodedata

_LETTERS = r"[^\W\d_]"
_DOC_NUMBER = rf"\d+(?:/\d+)*/{_LETTERS}[\w]*(?:-[\w]+)*"
_NUMBER = r"\d+(?:[.,]\d+)+"
_WORD = r"\w+"
_TOKEN = re.compile(f"{_DOC_NUMBER}|{_NUMBER}|{_WORD}")


def tokenize(text: str) -> list[str]:
    """Tách văn bản thành token BM25 (chữ thường, NFC)."""
    return _TOKEN.findall(unicodedata.normalize("NFC", text).lower())
