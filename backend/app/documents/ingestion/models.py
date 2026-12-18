"""Kiểu dữ liệu của hàng chờ nạp."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

JOB_STATUSES = ("queued", "processing", "ready", "failed")
MAX_FILE_BYTES = 30 * 1024 * 1024


@dataclass(frozen=True)
class JobRecord:
    job_id: str
    version_id: str
    doc_id: str
    version: str
    status: str
    requested_at: datetime
    finished_at: datetime | None
    error_code: str | None
    error_message: str | None
    temp_path: str | None
    queue_position: int | None


@dataclass
class UploadedForm:
    """Kết quả đọc multipart: trường văn bản và tệp đã lưu ở temp_dir."""

    fields: dict[str, str]
    file_path: Path | None
    filename: str | None
    content_type: str | None
    size: int
    sha256: str | None


@dataclass(frozen=True)
class SubmitResult:
    status_code: int
    body: dict[str, object]
