"""Quyết định quyền đọc tệp dưới /uploads/ cho một chủ thể đã đăng nhập."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from app.auth.principal import AuthPrincipal
from app.auth.roles import is_known_role, role_at_least
from app.documents.files.catalog import UploadedFileCatalog, UploadedFileRecord
from app.documents.files.paths import normalize_relative_path, resolve_inside


def can_read(record: UploadedFileRecord, principal: AuthPrincipal, today: date) -> bool:
    """Phiên bản đã duyệt, đang hiệu lực và role của phiên đạt access_role."""
    if not record.approved:
        return False
    if record.effective_date > today:
        return False
    if record.expires_on is not None and record.expires_on <= today:
        return False
    if not (is_known_role(principal.role) and is_known_role(record.access_role)):
        return False
    return role_at_least(principal.role, record.access_role)


def locate_readable_file(
    catalog: UploadedFileCatalog,
    uploads_dir: Path,
    raw_path: str,
    principal: AuthPrincipal,
    today: date,
) -> Path | None:
    """Trả đường dẫn tệp thật, hoặc None khi phải trả 404.

    Mọi lý do từ chối cùng trả None để client không phân biệt được tệp
    không tồn tại với tệp ngoài quyền.
    """
    relative = normalize_relative_path(raw_path)
    if relative is None:
        return None
    record = catalog.find_by_path(relative)
    if record is None or not can_read(record, principal, today):
        return None
    return resolve_inside(uploads_dir, relative)
