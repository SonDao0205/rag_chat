"""Validator và dựng trích dẫn (P3-E): tầng quy tắc, tầng mô hình, trích dẫn từ metadata.

Điểm vào: `Validator.validate`. Kết quả `ValidationResult.as_payload` theo hợp đồng
chat.internal.validator_result; `ValidationResult.citations` chỉ có khi đạt.
"""

from __future__ import annotations

from app.chat.verification.citations import build_citations
from app.chat.verification.types import Citation, ClaimVerdict, ValidationResult
from app.chat.verification.validator import Validator

__all__ = ["Citation", "ClaimVerdict", "ValidationResult", "Validator", "build_citations"]
