"""Chọn phiên bản đủ điều kiện (P2-D.2). Hàm thuần, không đụng DB.

Quy tắc theo docs/DATABASE.md mục 4:
- Chỉ xét tài liệu có nhóm và tài liệu bật context, role đạt ngưỡng
  access_role, phiên bản đã công bố.
- Mỗi tài liệu tính riêng. Với khóa (cohort) xác định, phạm vi riêng đã đến
  ngày hiệu lực được ưu tiên; phạm vi chung chỉ dùng khi chưa có bản riêng
  nào đến hiệu lực. Không có khóa thì chỉ phạm vi chung.
- Trong phạm vi được chọn lấy bản có effective_date gần nhất, không sau
  hôm nay. Bản được chọn đã hết hạn (expires_on <= hôm nay) thì tài liệu
  không còn nguồn nào: không quay lại bản cũ hay phạm vi chung.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from datetime import date

from app.accounts import role_meets
from app.documents.catalog.models import VersionRecord


def is_in_effect(version: VersionRecord, today: date) -> bool:
    """Đã đến hiệu lực và chưa hết hạn theo ngày Việt Nam."""
    if version.effective_date > today:
        return False
    return version.expires_on is None or version.expires_on > today


def passes_gates(version: VersionRecord, role: str) -> bool:
    """Cờ context của nhóm và tài liệu, cùng quyền role. Cấp tài liệu, không cấp bản."""
    return (
        version.group_context_enabled
        and version.context_enabled
        and role_meets(role, version.access_role)
    )


def _latest(versions: Iterable[VersionRecord], today: date) -> VersionRecord | None:
    started = [item for item in versions if item.effective_date <= today]
    if not started:
        return None
    return max(started, key=lambda item: (item.effective_date, item.created_at, item.version_id))


def current_version(
    versions: Iterable[VersionRecord],
    cohort: str | None,
    today: date,
) -> VersionRecord | None:
    """Phiên bản đang áp dụng của một tài liệu theo khóa, hoặc None."""
    published = [item for item in versions if item.publish_status == "published"]
    scoped = [item for item in published if cohort is not None and cohort in item.cohorts]
    general = [item for item in published if not item.cohorts]
    chosen = _latest(scoped, today) or _latest(general, today)
    if chosen is None or not is_in_effect(chosen, today):
        return None
    return chosen


def select_eligible(
    candidates: Iterable[VersionRecord],
    *,
    role: str,
    cohort: str | None,
    today: date,
) -> list[VersionRecord]:
    """Phiên bản được dùng làm nguồn cho role và khóa đã cho, theo thứ tự doc_id."""
    by_doc: dict[str, list[VersionRecord]] = defaultdict(list)
    for item in candidates:
        by_doc[item.doc_id].append(item)
    selected: list[VersionRecord] = []
    for doc_id in sorted(by_doc):
        versions = by_doc[doc_id]
        if not passes_gates(versions[0], role):
            continue
        chosen = current_version(versions, cohort, today)
        if chosen is not None:
            selected.append(chosen)
    return selected
