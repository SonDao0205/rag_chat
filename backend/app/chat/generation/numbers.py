"""Trích và chuẩn hóa số liệu để đối chiếu claim với nguồn (Generator và Validator dùng chung)."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

_MARKER = re.compile(r"\[\d+(?:\s*[,;]\s*\d+)*\]")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_THOUSANDS = re.compile(r"^\d{1,3}(?:[.,]\d{3})+$")


def _normalize(token: str) -> str:
    if _THOUSANDS.match(token):
        return re.sub(r"[.,]", "", token).lstrip("0") or "0"
    token = token.replace(",", ".")
    whole, dot, frac = token.partition(".")
    return (whole.lstrip("0") or "0") + dot + frac


def extract_numbers(text: str) -> set[str]:
    """Tập số đã chuẩn hóa trong `text`, bỏ qua mã trích dẫn kiểu `[1]`.

    `1.200.000` và `1,200,000` cùng thành `1200000`; `2,5` thành `2.5`; `01` thành `1`.
    """
    cleaned = _MARKER.sub(" ", unicodedata.normalize("NFC", text))
    return {_normalize(match) for match in _NUMBER.findall(cleaned)}


def missing_numbers(claim_text: str, sources: Iterable[str]) -> set[str]:
    """Số trong claim không xuất hiện ở bất kỳ đoạn nguồn nào."""
    available: set[str] = set()
    for source in sources:
        available |= extract_numbers(source)
    return extract_numbers(claim_text) - available
