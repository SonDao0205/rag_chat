"""Giao diện đọc danh mục tài liệu bàn giao cho P3-C (truy xuất) và W3 (phục vụ tệp).

Mọi hàm nhận kết nối psycopg của phía gọi và chỉ đọc. today mặc định là
ngày Việt Nam.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from app.accounts import role_meets
from app.core.db import DbConnection
from app.documents.catalog.models import ChunkRecord
from app.documents.catalog.repository import CatalogRepository
from app.documents.catalog.selection import is_in_effect, select_eligible
from app.stats.vietnam_day import vietnam_today

__all__ = ["can_open_file", "eligible_version_ids", "read_chunks"]


def eligible_version_ids(
    connection: DbConnection,
    *,
    role: str,
    cohort: str | None,
    today: date | None = None,
) -> list[str]:
    """version_id được dùng làm nguồn cho role và khóa đã cho (P2-D.2).

    Đã lọc cờ context của nhóm và tài liệu, quyền role, trạng thái công bố,
    ngày hiệu lực, phạm vi khóa. Tập này dùng cho Dense (`$in`) và BM25.
    """
    day = today if today is not None else vietnam_today()
    candidates = CatalogRepository(connection).list_published_versions()
    chosen = select_eligible(candidates, role=role, cohort=cohort, today=day)
    return [item.version_id for item in chosen]


def read_chunks(connection: DbConnection, version_ids: Sequence[str]) -> list[ChunkRecord]:
    """Chunk trong PostgreSQL của các phiên bản, theo hợp đồng chat.internal.chunk."""
    if not version_ids:
        return []
    return CatalogRepository(connection).read_chunks(version_ids)


def can_open_file(
    connection: DbConnection,
    *,
    file_path: str,
    role: str,
    today: date | None = None,
) -> bool:
    """Có được mở tệp nguồn có đường dẫn tương đối trong uploads/ không.

    Chỉ bản đã công bố. Role phải đạt access_role của tài liệu. Admin mở được
    mọi bản đã công bố; role khác chỉ mở bản đang trong hiệu lực. Cờ context
    không chặn mở tệp vì nó chỉ điều khiển truy xuất.
    """
    version = CatalogRepository(connection).find_version_by_file_path(file_path)
    if version is None or version.publish_status != "published":
        return False
    if not role_meets(role, version.access_role):
        return False
    if role_meets(role, "admin"):
        return True
    return is_in_effect(version, today if today is not None else vietnam_today())
