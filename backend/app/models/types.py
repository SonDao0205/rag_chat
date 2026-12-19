"""Kiểu dữ liệu dùng chung cho lớp gọi mô hình."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal


class ModelRole(StrEnum):
    """Vai trò của mô hình trong luồng hỏi đáp; mỗi vai có tên mô hình riêng."""

    PLANNER = "planner"
    GENERATOR = "generator"
    VALIDATOR = "validator"


type MessageRole = Literal["system", "user", "assistant"]
type ResponseFormat = Literal["text", "json"]


@dataclass(frozen=True, slots=True)
class ChatMessage:
    """Một lượt hội thoại gửi cho mô hình."""

    role: MessageRole
    content: str


@dataclass(frozen=True, slots=True)
class ModelReply:
    """Kết quả một lần gọi thành công."""

    content: str
    model: str
    role: ModelRole
    used_fallback: bool = False
    duration_ms: int = 0
