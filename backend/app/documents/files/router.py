"""Route GET và HEAD /uploads/{path} phục vụ tệp nguồn có kiểm tra quyền.

Cả GET, HEAD và yêu cầu Range đều đi qua cùng dependency cookie phiên và
cùng quyết định quyền. FileResponse của Starlette xử lý Range và HEAD sau
khi đường dẫn đã được xác minh.
"""

from __future__ import annotations

from typing import Annotated, cast

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse

from app.auth.dependencies import require_uploads_principal
from app.auth.principal import AuthPrincipal
from app.core.config import Settings
from app.core.errors import ApiError
from app.core.runtime import run_sync
from app.documents.files.catalog import UploadedFileCatalog
from app.documents.files.service import locate_readable_file
from app.stats.vietnam_day import vietnam_today

router = APIRouter(tags=["uploads"])

MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".txt": "text/plain; charset=utf-8",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
DEFAULT_MEDIA_TYPE = "application/octet-stream"

FILE_HEADERS = {
    "Content-Disposition": "inline",
    "Cache-Control": "private, no-store",
    "Accept-Ranges": "bytes",
    "X-Content-Type-Options": "nosniff",
}


def file_not_found() -> ApiError:
    return ApiError(404, "not_found", "Tệp không tồn tại hoặc tài khoản không có quyền đọc.")


def _catalog(request: Request) -> UploadedFileCatalog:
    catalog = cast(
        "UploadedFileCatalog | None",
        getattr(request.app.state, "uploaded_file_catalog", None),
    )
    if catalog is None:
        # Chưa có nguồn dữ liệu quyền thì từ chối thay vì phục vụ tệp chưa kiểm tra.
        raise ApiError(503, "service_unavailable", "Kiểm tra quyền đọc tệp chưa được cấu hình.")
    return catalog


@router.api_route("/uploads/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
async def serve_upload(
    path: str,
    request: Request,
    principal: Annotated[AuthPrincipal, Depends(require_uploads_principal)],
) -> FileResponse:
    settings: Settings = request.app.state.settings
    file_path = await run_sync(
        request,
        locate_readable_file,
        _catalog(request),
        settings.uploads_dir,
        path,
        principal,
        vietnam_today(),
    )
    if file_path is None:
        raise file_not_found()
    suffix = file_path.suffix.lower()
    return FileResponse(
        file_path,
        media_type=MEDIA_TYPES.get(suffix, DEFAULT_MEDIA_TYPE),
        headers=FILE_HEADERS,
    )
