"""Ghép câu hỏi gốc với phần bổ sung của người dùng."""

from __future__ import annotations

from app.chat.routing.cohort import extract_cohort


def merge_supplement(original: str, supplement: str) -> str:
    """Nối `supplement` (văn bản tự do) vào `original` thành một câu hỏi."""
    original = original.strip()
    supplement = supplement.strip()
    if not supplement:
        return original
    if not original:
        return supplement
    return f"{original}\n{supplement}"


def resolve_cohort(supplement: str, profile_cohort: str | None) -> tuple[str | None, str]:
    """Khóa áp dụng sau bổ sung và nguồn của nó: phần bổ sung ưu tiên hơn hồ sơ."""
    from_supplement = extract_cohort(supplement)
    if from_supplement is not None:
        return from_supplement, "question"
    if profile_cohort:
        return profile_cohort, "profile"
    return None, "none"
