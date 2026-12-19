"""Phân loại câu hỏi bằng quy tắc: direct, multi_intent, ambiguous, out_of_scope.

Quy tắc chạy theo thứ tự: ngoài phạm vi, có số hiệu văn bản (direct), thiếu khóa ảnh hưởng
đáp án (ambiguous), nhiều ý hoặc so sánh (multi_intent). Không rõ thì coi là direct.
"""

from __future__ import annotations

import re
import unicodedata

from app.chat.routing.cohort import extract_cohort
from app.chat.routing.types import Classification, CohortSource

_DOC_NUMBER = re.compile(r"\d+(?:/\d+)*/[^\W\d_][\w]*(?:-[\w]+)*")

_OUT_OF_SCOPE = re.compile(
    r"(?:lịch thi|điểm(?: thi| số| tổng kết)?|thời khóa biểu|thời khoá biểu|học phí đã đóng"
    r"|công nợ|kết quả học tập)\s+(?:của\s+)?(?:tôi|em|mình)\b"
    r"|thời tiết|giá vàng|tỷ giá|bóng đá|nấu ăn|công thức nấu|viết (?:code|mã|chương trình)"
    r"|làm thơ|kể chuyện cười|xổ số",
    re.IGNORECASE,
)

_COHORT_DEPENDENT = re.compile(
    r"điều kiện tốt nghiệp|tốt nghiệp|chuẩn đầu ra|chuẩn ngoại ngữ|ngoại ngữ đầu ra"
    r"|chương trình đào tạo|khung chương trình|học phí|số tín chỉ|tín chỉ tối thiểu"
    r"|quy chế đào tạo|xét tốt nghiệp",
    re.IGNORECASE,
)

_MULTI_INTENT = re.compile(
    r"so sánh|khác nhau|giống nhau|đồng thời|vừa .+ vừa|cũng như|\?.+\?"
    r"|(?:\bvà\b|\bhoặc\b|,).+(?:\bvà\b|\bcũng\b|\bđồng thời\b)"
    r"|điều kiện .+ và .+",
    re.IGNORECASE,
)


def has_document_number(question: str) -> bool:
    return _DOC_NUMBER.search(question) is not None


def resolve_cohort_source(
    question: str, profile_cohort: str | None
) -> tuple[str | None, CohortSource]:
    """Khóa áp dụng và nguồn: câu hỏi ưu tiên hơn hồ sơ, rồi không có."""
    from_question = extract_cohort(question)
    if from_question is not None:
        return from_question, "question"
    if profile_cohort:
        return profile_cohort, "profile"
    return None, "none"


def classify(question: str, *, profile_cohort: str | None = None) -> Classification:
    """Phân loại một câu hỏi; `profile_cohort` là khóa trong hồ sơ người hỏi."""
    text = unicodedata.normalize("NFC", question)
    if _OUT_OF_SCOPE.search(text):
        return Classification.OUT_OF_SCOPE
    if has_document_number(text):
        return Classification.DIRECT
    cohort, _ = resolve_cohort_source(text, profile_cohort)
    if cohort is None and _COHORT_DEPENDENT.search(text):
        return Classification.AMBIGUOUS
    if _MULTI_INTENT.search(text):
        return Classification.MULTI_INTENT
    return Classification.DIRECT
