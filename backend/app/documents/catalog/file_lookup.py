"""Tra bản ghi phiên bản theo đường dẫn tệp cho route /uploads/ (P2-F)."""

from __future__ import annotations

from psycopg_pool import ConnectionPool

from app.documents.catalog.repository import CatalogRepository
from app.documents.files.catalog import UploadedFileRecord


class PostgresUploadedFileCatalog:
    """Thỏa UploadedFileCatalog. Tài liệu đã xóa vĩnh viễn không còn bản ghi nên trả None."""

    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def find_by_path(self, relative_path: str) -> UploadedFileRecord | None:
        with self._pool.connection() as connection:
            version = CatalogRepository(connection).find_version_by_file_path(relative_path)
        if version is None:
            return None
        return UploadedFileRecord(
            relative_path=relative_path,
            access_role=version.access_role,
            effective_date=version.effective_date,
            expires_on=version.expires_on,
            approved=version.publish_status == "published",
        )
