"""Mô hình đầu vào/đầu ra cho API /users theo hợp đồng đã duyệt.

Trường phản hồi bám sát contracts/auth/users_*.json. Mật khẩu và hash
không bao giờ nằm trong mô hình phản hồi.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.accounts.models import normalize_email

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _check_email(value: str) -> str:
    normalized = normalize_email(value)
    if not EMAIL_PATTERN.match(normalized):
        raise ValueError("Email không hợp lệ.")
    return normalized


class UserCreateRequest(_StrictModel):
    email: str
    full_name: str = Field(min_length=1, max_length=200)
    role: Literal["student", "lecturer", "admin"]
    cohort: str | None = Field(default=None, max_length=50)
    temporary_password: str = Field(min_length=1)

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        return _check_email(value)


class ImportRowRequest(_StrictModel):
    """Một dòng CSV hợp lệ. Mật khẩu tạm do máy chủ sinh, không nằm trong tệp."""

    email: str
    full_name: str = Field(min_length=1, max_length=200)
    role: Literal["student", "lecturer", "admin"]
    cohort: str | None = Field(default=None, max_length=50)

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        return _check_email(value)


class UserUpdateRequest(_StrictModel):
    """PATCH: chỉ trường có mặt mới được cập nhật (dùng model_fields_set)."""

    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    role: Literal["student", "lecturer", "admin"] | None = None
    cohort: str | None = Field(default=None, max_length=50)
    status: Literal["active", "locked"] | None = None


class PasswordResetRequest(_StrictModel):
    temporary_password: str = Field(min_length=1)


class UserOut(BaseModel):
    user_id: str
    email: str
    full_name: str
    role: str
    cohort: str | None
    status: str
    is_change_pass: bool


class UserListOut(BaseModel):
    items: list[UserOut]
    total: int


class UserEnvelope(BaseModel):
    user: UserOut


class PasswordResetOut(BaseModel):
    revoked_sessions: int
    user_id: str
    status: str
    is_change_pass: bool


class ImportErrorOut(BaseModel):
    code: str
    message: str


class ImportRowOut(BaseModel):
    row: int
    status: Literal["created", "duplicate", "error"]
    email: str
    user_id: str | None = None
    temporary_password: str | None = None
    error: ImportErrorOut | None = None


class ImportSummaryOut(BaseModel):
    total: int
    created: int
    duplicate: int
    errors: int


class ImportOut(BaseModel):
    results: list[ImportRowOut]
    summary: ImportSummaryOut
