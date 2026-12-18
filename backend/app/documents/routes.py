"""Router HTTP của tài liệu và nhóm tài liệu (P2-D, P2-E) theo contracts/documents.

Controller chỉ đọc request, kiểm quyền admin, gọi service và đổi lỗi
nghiệp vụ sang ApiError. Mọi truy vấn DB nằm trong service và repository.
Tệp KHÔNG bật `from __future__ import annotations` vì dùng
`Annotated[..., Depends(...)]`, FastAPI cần phân giải chú thích ở runtime.
Route /documents/jobs/{job_id} đăng ký trước /documents/{doc_id}.
"""

import json
from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ValidationError

from app.auth.dependencies import require_admin
from app.auth.principal import AuthPrincipal
from app.core.db import DbConnection
from app.core.errors import ApiError
from app.core.runtime import run_sync
from app.documents.catalog.models import CatalogError
from app.documents.catalog.schemas import (
    DocumentUpdateRequest,
    GroupCreateRequest,
    GroupUpdateRequest,
    VersionUpdateRequest,
)
from app.documents.catalog.service import CatalogService
from app.documents.ingestion.multipart_reader import read_upload
from app.documents.ingestion.service import IngestionService, to_api_error
from app.documents.ingestion.worker import IngestionWorker

GROUP_CREATE_INVALID = "Tên nhóm tài liệu rỗng hoặc vượt độ dài cho phép."
DOC_UPDATE_INVALID = "group_id hoặc access_role không hợp lệ."
VERSION_UPDATE_INVALID = "Tiêu đề, khóa hoặc ngày hiệu lực của phiên bản không hợp lệ."

router = APIRouter(tags=["documents"])


def _catalog(request: Request) -> CatalogService:
    service: CatalogService = request.app.state.catalog_service
    return service


def _ingestion(request: Request) -> IngestionService:
    service: IngestionService = request.app.state.ingestion_service
    return service


async def _call[T](request: Request, func: Callable[[DbConnection], T]) -> T:
    """Chạy func đồng bộ với một kết nối pool trong thread pool, đổi CatalogError sang ApiError."""

    def runner() -> T:
        with request.app.state.db_pool.connection() as connection:
            return func(connection)

    try:
        return await run_sync(request, runner)
    except CatalogError as error:
        raise to_api_error(error) from error


async def _read_payload[T: BaseModel](request: Request, model: type[T], message: str) -> T:
    try:
        raw = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ApiError(422, "invalid_input", message) from exc
    if not isinstance(raw, dict):
        raise ApiError(422, "invalid_input", message)
    try:
        return model.model_validate(raw)
    except ValidationError as exc:
        raise ApiError(422, "invalid_input", message) from exc


AdminDep = Annotated[AuthPrincipal, Depends(require_admin)]


# ---- tác vụ nạp (đăng ký trước /documents/{doc_id}) ------------------------


@router.get("/documents/jobs/{job_id}")
async def get_job(job_id: str, request: Request, admin: AdminDep) -> dict[str, object]:
    del admin
    service = _ingestion(request)
    return await _call(request, lambda connection: service.job_status(connection, job_id))


@router.post("/documents")
async def upload_document(request: Request, admin: AdminDep) -> JSONResponse:
    settings = request.app.state.settings
    form = await read_upload(request, settings.temp_dir)
    service = _ingestion(request)
    worker: IngestionWorker = request.app.state.ingestion_worker
    result = await _call(
        request,
        lambda connection: service.submit(
            connection,
            form=form,
            actor_user_id=admin.user_id,
            request_id=request.state.request_id,
        ),
    )
    worker.notify()
    return JSONResponse(result.body, status_code=result.status_code)


# ---- tài liệu ------------------------------------------------------------


@router.get("/documents")
async def list_documents(request: Request, admin: AdminDep) -> dict[str, object]:
    del admin
    catalog = _catalog(request)
    return await _call(request, catalog.list_documents)


@router.get("/documents/{doc_id}/versions")
async def list_versions(doc_id: str, request: Request, admin: AdminDep) -> dict[str, object]:
    del admin
    catalog = _catalog(request)
    return await _call(request, lambda connection: catalog.list_versions(connection, doc_id))


@router.patch("/documents/{doc_id}")
async def update_document(doc_id: str, request: Request, admin: AdminDep) -> dict[str, object]:
    payload = await _read_payload(request, DocumentUpdateRequest, DOC_UPDATE_INVALID)
    catalog = _catalog(request)
    return await _call(
        request,
        lambda connection: catalog.update_document(
            connection,
            doc_id=doc_id,
            actor_user_id=admin.user_id,
            request_id=request.state.request_id,
            payload=payload,
        ),
    )


@router.patch("/documents/{doc_id}/versions/{version}")
async def update_version(
    doc_id: str, version: str, request: Request, admin: AdminDep
) -> dict[str, object]:
    payload = await _read_payload(request, VersionUpdateRequest, VERSION_UPDATE_INVALID)
    catalog = _catalog(request)
    return await _call(
        request,
        lambda connection: catalog.update_version(
            connection,
            doc_id=doc_id,
            version=version,
            actor_user_id=admin.user_id,
            request_id=request.state.request_id,
            payload=payload,
        ),
    )


@router.delete("/documents/{doc_id}", status_code=204)
async def delete_document(doc_id: str, request: Request, admin: AdminDep) -> Response:
    catalog = _catalog(request)
    ingestion = _ingestion(request)

    def work(connection: DbConnection) -> None:
        catalog.delete_document(
            connection,
            doc_id=doc_id,
            actor_user_id=admin.user_id,
            request_id=request.state.request_id,
        )
        # Bản ghi đã mất quyền truy xuất. Dọn tệp, vector, BM25 và nếu lỗi thì
        # document_cleanup còn lại để chạy lại khi khởi động.
        ingestion.run_cleanup(connection)

    await _call(request, work)
    return Response(status_code=204)


# ---- nhóm tài liệu --------------------------------------------------------


@router.get("/document-groups")
async def list_groups(request: Request, admin: AdminDep) -> dict[str, Any]:
    del admin
    catalog = _catalog(request)
    items = await _call(request, catalog.list_groups)
    return {"items": items, "total": len(items)}


@router.post("/document-groups")
async def create_group(request: Request, admin: AdminDep) -> JSONResponse:
    payload = await _read_payload(request, GroupCreateRequest, GROUP_CREATE_INVALID)
    catalog = _catalog(request)
    body = await _call(
        request,
        lambda connection: catalog.create_group(
            connection,
            actor_user_id=admin.user_id,
            request_id=request.state.request_id,
            payload=payload,
        ),
    )
    return JSONResponse(body, status_code=201)


@router.patch("/document-groups/{group_id}")
async def update_group(group_id: str, request: Request, admin: AdminDep) -> dict[str, object]:
    payload = await _read_payload(request, GroupUpdateRequest, GROUP_CREATE_INVALID)
    catalog = _catalog(request)
    return await _call(
        request,
        lambda connection: catalog.update_group(
            connection,
            group_id=group_id,
            actor_user_id=admin.user_id,
            request_id=request.state.request_id,
            payload=payload,
        ),
    )


@router.delete("/document-groups/{group_id}", status_code=204)
async def delete_group(group_id: str, request: Request, admin: AdminDep) -> Response:
    catalog = _catalog(request)
    await _call(
        request,
        lambda connection: catalog.delete_group(
            connection,
            group_id=group_id,
            actor_user_id=admin.user_id,
            request_id=request.state.request_id,
        ),
    )
    return Response(status_code=204)
