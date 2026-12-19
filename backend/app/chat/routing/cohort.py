"""Nhận diện khóa (cohort) trong câu hỏi, dùng chung cho định tuyến và làm rõ.

Khóa chuẩn hóa dạng `K2022`, khớp dữ liệu hồ sơ. Nhận `K2022`, `k 2022`, `khóa 2022`,
và `khoá 2022`. Chỉ nhận năm đủ 4 chữ số, không đoán `K22`.
"""

from __future__ import annotations

import re
import unicodedata

_COHORT = re.compile(r"(?<!\w)(?:k\s?|kh(?:óa|oá|oa)\s*)(\d{4})(?!\d)", re.IGNORECASE)


def extract_cohorts(text: str) -> list[str]:
    """Các khóa xuất hiện trong `text`, theo thứ tự xuất hiện, không trùng."""
    normalized = unicodedata.normalize("NFC", text)
    found: list[str] = []
    for match in _COHORT.finditer(normalized):
        cohort = f"K{match.group(1)}"
        if cohort not in found:
            found.append(cohort)
    return found


def extract_cohort(text: str) -> str | None:
    """Khóa đầu tiên trong `text`, hoặc None."""
    cohorts = extract_cohorts(text)
    return cohorts[0] if cohorts else None
