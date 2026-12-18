"""Kiểm tra tệp và metadata của POST /documents (415 và 422 theo hợp đồng upload)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from app.core.errors import ApiError
from app.documents.catalog.models import ACCESS_ROLES
from app.documents.catalog.service import normalize_cohorts
from app.documents.ingestion.models import UploadedForm
from app.documents.ingestion.multipart_reader import invalid_upload

UNSUPPORTED_MESSAGE = "Chỉ chấp nhận PDF có lớp văn bản, DOCX hoặc TXT."

_ID = re.compile(r"^\w[\w.\-]*$")
DOC_ID_MAX = 100
VERSION_MAX = 50
TITLE_MAX = 500
ISSUER_MAX = 200
NOTE_MAX = 2000

_MIME_BY_FORMAT = {
    "pdf": {"application/pdf"},
    "docx": {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"},
    "txt": {"text/plain"},
}
_NEUTRAL_MIME = {"", "application/octet-stream"}


def unsupported() -> ApiError:
    return ApiError(415, "unsupported_media_type", UNSUPPORTED_MESSAGE)


@dataclass(frozen=True)
class SubmissionMetadata:
    doc_id: str
    version: str
    title: str
    issuer: str
    group_id: str
    access_role: str
    context_enabled: bool
    cohorts: list[str]
    effective_date: date
    expires_on: date | None
    source_note: str | None


def detect_format(form: UploadedForm) -> str:
    """Định dạng pdf|docx|txt từ phần mở rộng, MIME và magic bytes. 415 nếu không khớp."""
    if form.file_path is None or form.filename is None:
        raise invalid_upload()
    extension = Path(form.filename).suffix.lower().lstrip(".")
    if extension not in _MIME_BY_FORMAT:
        raise unsupported()
    mime = (form.content_type or "").split(";")[0].strip().lower()
    if mime not in _NEUTRAL_MIME and mime not in _MIME_BY_FORMAT[extension]:
        raise unsupported()
    with form.file_path.open("rb") as handle:
        head = handle.read(8192)
    if extension == "pdf" and not head.startswith(b"%PDF-"):
        raise unsupported()
    if extension == "docx" and not head.startswith(b"PK\x03\x04"):
        raise unsupported()
    if extension == "txt":
        if b"\x00" in head:
            raise unsupported()
        try:
            head.decode("utf-8")
        except UnicodeDecodeError as exc:
            # Cắt giữa một ký tự nhiều byte là hợp lệ; chỉ lỗi ở giữa dữ liệu mới loại.
            if exc.start < len(head) - 4:
                raise unsupported() from exc
    return extension


def _required(fields: dict[str, str], name: str, limit: int) -> str:
    value = fields.get(name, "").strip()
    if not value or len(value) > limit:
        raise invalid_upload()
    return value


def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value.strip())
    except ValueError as exc:
        raise invalid_upload() from exc


def parse_metadata(fields: dict[str, str]) -> SubmissionMetadata:
    doc_id = _required(fields, "doc_id", DOC_ID_MAX)
    version = _required(fields, "version", VERSION_MAX)
    if not _ID.match(doc_id) or not _ID.match(version):
        raise invalid_upload()
    title = _required(fields, "title", TITLE_MAX)
    issuer = fields.get("issuer", "").strip()
    if len(issuer) > ISSUER_MAX:
        raise invalid_upload()
    group_id = _required(fields, "group_id", 100)
    access_role = fields.get("access_role", "").strip()
    if access_role not in ACCESS_ROLES:
        raise invalid_upload()
    flag = fields.get("context_enabled", "true").strip().lower()
    if flag not in {"true", "false"}:
        raise invalid_upload()
    try:
        raw_cohorts = json.loads(fields.get("cohorts", "[]"))
    except json.JSONDecodeError as exc:
        raise invalid_upload() from exc
    if not isinstance(raw_cohorts, list) or not all(isinstance(item, str) for item in raw_cohorts):
        raise invalid_upload()
    cohorts = normalize_cohorts(raw_cohorts)
    if cohorts is None:
        raise invalid_upload()
    effective = _parse_date(fields.get("effective_date", ""))
    expires_raw = fields.get("expires_on", "").strip()
    expires = _parse_date(expires_raw) if expires_raw else None
    if expires is not None and expires <= effective:
        raise invalid_upload()
    note = fields.get("source_note", "").strip() or None
    if note is not None and len(note) > NOTE_MAX:
        raise invalid_upload()
    return SubmissionMetadata(
        doc_id=doc_id,
        version=version,
        title=title,
        issuer=issuer,
        group_id=group_id,
        access_role=access_role,
        context_enabled=flag == "true",
        cohorts=cohorts,
        effective_date=effective,
        expires_on=expires,
        source_note=note,
    )
