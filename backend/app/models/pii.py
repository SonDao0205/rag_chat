"""Che thông tin cá nhân trước khi gửi nội dung tới mô hình.

Che email, số điện thoại Việt Nam, số CCCD 12 chữ số và mã sinh viên dạng cá nhân
(ví dụ B21DCCN001). Số hiệu văn bản như 123/QĐ-HV được giữ nguyên vì cần cho truy xuất.
Bộ lọc dựa trên mẫu, nên không bắt được mọi trường hợp; xem docs/CHECK.md.
"""

from __future__ import annotations

import re

EMAIL_MASK = "[EMAIL]"
PHONE_MASK = "[SĐT]"
CCCD_MASK = "[CCCD]"
STUDENT_ID_MASK = "[MÃ_SV]"

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_CCCD = re.compile(r"(?<![\d/])\d{12}(?![\d/])")
_STUDENT_ID = re.compile(r"(?<![\w/])[A-Z]\d{2}[A-Z]{2,6}\d{2,4}(?![\w/])", re.IGNORECASE)
# Đầu số +84 hoặc 0, theo sau là 9-10 chữ số, cho phép dấu cách, chấm, gạch ngang.
_PHONE = re.compile(r"(?<![\d/])(?:\+84|0)(?:[\s.-]?\d){9,10}(?![\d/])")


def mask_pii(text: str) -> str:
    """Thay thông tin cá nhân trong `text` bằng nhãn che."""
    masked = _EMAIL.sub(EMAIL_MASK, text)
    masked = _CCCD.sub(CCCD_MASK, masked)
    masked = _STUDENT_ID.sub(STUDENT_ID_MASK, masked)
    return _PHONE.sub(PHONE_MASK, masked)
