"""Lớp gọi mô hình ngôn ngữ: khách HTTP, lỗi, che PII."""

from __future__ import annotations

from app.models.client import HttpModelClient, ModelClient
from app.models.errors import (
    ModelBadResponse,
    ModelDeadlineExceeded,
    ModelError,
    ModelNotConfigured,
    ModelTimeout,
    ModelUnavailable,
)
from app.models.pii import mask_pii
from app.models.types import ChatMessage, ModelReply, ModelRole, ResponseFormat

__all__ = [
    "ChatMessage",
    "HttpModelClient",
    "ModelBadResponse",
    "ModelClient",
    "ModelDeadlineExceeded",
    "ModelError",
    "ModelNotConfigured",
    "ModelReply",
    "ModelRole",
    "ModelTimeout",
    "ModelUnavailable",
    "ResponseFormat",
    "mask_pii",
]
