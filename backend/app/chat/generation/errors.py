"""Lỗi định kiểu của Generator để điều phối quyết định sinh lại trong ngân sách."""

from __future__ import annotations

from typing import Final

MALFORMED_JSON: Final = "malformed_json"
EMPTY_ANSWER: Final = "empty_answer"
NO_CLAIMS: Final = "no_claims"
UNKNOWN_CITATION: Final = "unknown_citation"
UNCITED_CLAIM: Final = "uncited_claim"
MISSING_INLINE_CITATION: Final = "missing_inline_citation"
UNSUPPORTED_NUMBER: Final = "unsupported_number"


class DraftFormatError(Exception):
    """Phản hồi của mô hình không thành bản nháp hợp lệ.

    `code` là một trong các hằng ở module này; thông điệp không chứa nội dung bản nháp.
    """

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
