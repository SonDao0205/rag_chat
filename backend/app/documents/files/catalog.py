"""Giao diện dữ liệu tệp nguồn mà P2-F cần từ kho tài liệu của P2-D.

P2-F tự quyết định quyền đọc từ bản ghi này nên P2-D chỉ cần tra đúng một
phiên bản theo đường dẫn tương đối đã chuẩn hóa. Tài liệu đã xóa vĩnh viễn
không còn bản ghi nên catalog trả None.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Protocol


@dataclass(frozen=True)
class UploadedFileRecord:
    """Phiên bản tài liệu sở hữu một tệp dưới uploads/."""

    relative_path: str
    access_role: str
    effective_date: date
    expires_on: date | None
    approved: bool


class UploadedFileCatalog(Protocol):
    """Tra bản ghi phiên bản theo đường dẫn tương đối trong uploads/.

    Hàm đồng bộ, được gọi qua run_sync. Đường dẫn đã chuẩn hóa dạng POSIX,
    không có đoạn rỗng, "." hay "..".
    """

    def find_by_path(self, relative_path: str) -> UploadedFileRecord | None: ...
