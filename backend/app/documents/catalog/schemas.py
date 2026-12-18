"""Mô hình thân request JSON của nhóm, tài liệu và phiên bản (P2-D, P2-E)."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class GroupCreateRequest(_StrictModel):
    name: str
    context_enabled: bool = True


class GroupUpdateRequest(_StrictModel):
    name: str
    context_enabled: bool


class DocumentUpdateRequest(_StrictModel):
    group_id: str = Field(min_length=1)
    access_role: str
    context_enabled: bool


class VersionUpdateRequest(_StrictModel):
    # strict=True từ chối chuỗi ngày cho kiểu date, nên khai báo str rồi đổi ở service.
    title: str
    cohorts: list[str]
    effective_date: str
    expires_on: str | None = None


def parse_iso_date(value: str) -> date:
    return date.fromisoformat(value)
