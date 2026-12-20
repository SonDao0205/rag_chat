"""Mã làm rõ cho câu hỏi mơ hồ: lưu, khóa một lần dùng, ghép phần bổ sung."""

from __future__ import annotations

from app.chat.clarification.errors import ClarificationConflict, ClarificationNotFound
from app.chat.clarification.merge import merge_supplement, resolve_cohort
from app.chat.clarification.repository import ClarificationRecord, ClarificationRepository
from app.chat.clarification.service import ClarificationService

__all__ = [
    "ClarificationConflict",
    "ClarificationNotFound",
    "ClarificationRecord",
    "ClarificationRepository",
    "ClarificationService",
    "merge_supplement",
    "resolve_cohort",
]
