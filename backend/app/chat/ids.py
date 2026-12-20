"""Sinh mã định danh có tiền tố cho phiên, tin nhắn và câu trả lời."""

from __future__ import annotations

from uuid import uuid4


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:20]}"
