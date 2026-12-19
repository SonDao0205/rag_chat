"""Bản thật của SourceAccess dựa trên danh mục tài liệu (P2-D)."""

from __future__ import annotations

from typing import Final

from app.core.db import DbConnection
from app.documents.catalog.public import can_open_file

UPLOADS_PREFIX: Final = "/uploads/"


class CatalogSourceAccess:
    """Kiểm quyền mở tệp theo bản đã công bố, role và hiệu lực."""

    def can_open(self, connection: DbConnection, file_url: str, role: str) -> bool:
        if not file_url.startswith(UPLOADS_PREFIX):
            return False
        file_path = file_url[len(UPLOADS_PREFIX) :]
        return can_open_file(connection, file_path=file_path, role=role)
