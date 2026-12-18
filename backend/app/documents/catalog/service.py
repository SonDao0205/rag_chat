"""Nghiệp vụ danh mục tài liệu (P2-D): nhóm, tài liệu, phiên bản, xóa vĩnh viễn.

Mỗi thao tác ghi chạy trong một giao dịch PostgreSQL rồi commit rõ ràng, nên
không phụ thuộc thời điểm pool trả kết nối. Lỗi nghiệp vụ ném CatalogError
với mã và thông báo của hợp đồng; tầng HTTP đổi sang ApiError.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date

from psycopg.errors import UniqueViolation

from app.core.db import DbConnection
from app.core.timestamps import format_iso_utc
from app.documents.catalog.models import (
    ACCESS_ROLES,
    CatalogError,
    DocumentRecord,
    GroupRecord,
    VersionRecord,
)
from app.documents.catalog.repository import CatalogRepository, GroupRepository
from app.documents.catalog.schemas import (
    DocumentUpdateRequest,
    GroupCreateRequest,
    GroupUpdateRequest,
    VersionUpdateRequest,
    parse_iso_date,
)
from app.documents.catalog.selection import is_in_effect
from app.stats.vietnam_day import vietnam_today

GROUP_NAME_MAX = 100
COHORT_MAX = 50

GROUP_NOT_FOUND = CatalogError(404, "not_found", "Không tìm thấy nhóm tài liệu.")
GROUP_INVALID_NAME = "Tên nhóm tài liệu rỗng hoặc vượt độ dài cho phép."
DOC_NOT_FOUND = CatalogError(404, "not_found", "Không tìm thấy tài liệu.")
VERSION_NOT_FOUND = CatalogError(404, "not_found", "Không tìm thấy phiên bản tài liệu.")
EFFECTIVE_CONFLICT = CatalogError(
    409,
    "effective_date_conflict",
    "Trong cùng phạm vi khóa đã có bản khác bắt đầu cùng ngày.",
)
DOCUMENT_BUSY = CatalogError(
    409,
    "document_busy",
    "Tài liệu đang có tác vụ nạp queued hoặc processing, chưa thể xóa.",
)
DOC_UPDATE_INVALID = "group_id hoặc access_role không hợp lệ."
EXPIRY_INVALID = "expires_on phải sau effective_date."
VERSION_UPDATE_INVALID = "Tiêu đề, khóa hoặc ngày hiệu lực của phiên bản không hợp lệ."


def file_url(file_path: str | None) -> str | None:
    return None if file_path is None else f"/uploads/{file_path}"


def normalize_cohorts(values: Sequence[str]) -> list[str] | None:
    """Cắt khoảng trắng, bỏ trùng, giữ thứ tự. None nếu có phần tử rỗng hoặc quá dài."""
    result: list[str] = []
    for value in values:
        cleaned = value.strip()
        if not cleaned or len(cleaned) > COHORT_MAX:
            return None
        if cleaned not in result:
            result.append(cleaned)
    return result


def display_version(versions: Sequence[VersionRecord], today: date) -> VersionRecord | None:
    """Bản đã công bố có hiệu lực bắt đầu gần nhất, ưu tiên phạm vi chung khi trùng ngày."""
    started = [
        item
        for item in versions
        if item.publish_status == "published" and item.effective_date <= today
    ]
    if not started:
        return None
    return max(
        started,
        key=lambda item: (item.effective_date, not item.cohorts, item.created_at, item.version_id),
    )


def group_payload(record: GroupRecord) -> dict[str, object]:
    return {
        "group_id": record.group_id,
        "name": record.name,
        "context_enabled": record.context_enabled,
        "document_count": record.document_count,
        "context_document_count": record.context_document_count,
        "created_at": format_iso_utc(record.created_at),
        "updated_at": format_iso_utc(record.updated_at),
    }


@dataclass(frozen=True)
class DeleteOutcome:
    doc_id: str
    version_ids: list[str]
    file_paths: list[str]


class CatalogService:
    def __init__(self, *, today: Callable[[], date] = vietnam_today) -> None:
        self._today = today

    # ---- nhóm -------------------------------------------------------------

    @staticmethod
    def _clean_group_name(name: str) -> str:
        cleaned = name.strip()
        if not cleaned or len(cleaned) > GROUP_NAME_MAX:
            raise CatalogError(422, "invalid_input", GROUP_INVALID_NAME)
        return cleaned

    def list_groups(self, connection: DbConnection) -> list[dict[str, object]]:
        records = GroupRepository(connection).list_groups()
        connection.commit()
        return [group_payload(record) for record in records]

    def create_group(
        self,
        connection: DbConnection,
        *,
        actor_user_id: str,
        request_id: str,
        payload: GroupCreateRequest,
    ) -> dict[str, object]:
        name = self._clean_group_name(payload.name)
        groups = GroupRepository(connection)
        try:
            with connection.transaction():
                if groups.name_taken(name):
                    raise CatalogError(409, "group_exists", "Tên nhóm tài liệu đã tồn tại.")
                group_id = groups.insert(name, payload.context_enabled)
                CatalogRepository(connection).write_audit(
                    actor_user_id=actor_user_id,
                    action="document_group.create",
                    request_id=request_id,
                    detail={"group_id": group_id, "name": name},
                )
        except UniqueViolation as exc:
            raise CatalogError(409, "group_exists", "Tên nhóm tài liệu đã tồn tại.") from exc
        connection.commit()
        record = groups.find(group_id)
        connection.commit()
        assert record is not None
        return group_payload(record)

    def update_group(
        self,
        connection: DbConnection,
        *,
        group_id: str,
        actor_user_id: str,
        request_id: str,
        payload: GroupUpdateRequest,
    ) -> dict[str, object]:
        name = self._clean_group_name(payload.name)
        groups = GroupRepository(connection)
        try:
            with connection.transaction():
                if groups.find(group_id, lock=True) is None:
                    raise GROUP_NOT_FOUND
                if groups.name_taken(name, exclude_group_id=group_id):
                    raise CatalogError(409, "group_exists", "Tên nhóm tài liệu đã tồn tại.")
                groups.update(group_id, name, payload.context_enabled)
                CatalogRepository(connection).write_audit(
                    actor_user_id=actor_user_id,
                    action="document_group.update",
                    request_id=request_id,
                    detail={
                        "group_id": group_id,
                        "name": name,
                        "context_enabled": payload.context_enabled,
                    },
                )
        except UniqueViolation as exc:
            raise CatalogError(409, "group_exists", "Tên nhóm tài liệu đã tồn tại.") from exc
        connection.commit()
        record = groups.find(group_id)
        connection.commit()
        assert record is not None
        return group_payload(record)

    def delete_group(
        self,
        connection: DbConnection,
        *,
        group_id: str,
        actor_user_id: str,
        request_id: str,
    ) -> None:
        groups = GroupRepository(connection)
        with connection.transaction():
            if groups.find(group_id, lock=True) is None:
                raise GROUP_NOT_FOUND
            if groups.count_documents(group_id) > 0:
                raise CatalogError(
                    409, "group_not_empty", "Nhóm tài liệu còn tài liệu, chưa thể xóa."
                )
            groups.delete(group_id)
            CatalogRepository(connection).write_audit(
                actor_user_id=actor_user_id,
                action="document_group.delete",
                request_id=request_id,
                detail={"group_id": group_id},
            )
        connection.commit()

    # ---- đọc tài liệu và phiên bản ----------------------------------------

    def list_documents(self, connection: DbConnection) -> dict[str, object]:
        repo = CatalogRepository(connection)
        today = self._today()
        documents = repo.list_documents()
        by_doc: dict[str, list[VersionRecord]] = defaultdict(list)
        for version in repo.list_versions():
            by_doc[version.doc_id].append(version)
        jobs = repo.latest_jobs()
        connection.commit()
        items = [
            self._document_item(document, by_doc.get(document.doc_id, []), jobs, today)
            for document in documents
        ]
        return {"items": items, "total": len(items)}

    def _document_item(
        self,
        document: DocumentRecord,
        versions: Sequence[VersionRecord],
        jobs: dict[str, dict[str, object]],
        today: date,
    ) -> dict[str, object]:
        shown = display_version(versions, today)
        current: dict[str, object] | None = None
        if shown is not None:
            current = {
                "version": shown.version,
                "version_id": shown.version_id,
                "effective_date": shown.effective_date.isoformat(),
                "expires_on": None if shown.expires_on is None else shown.expires_on.isoformat(),
                "cohorts": list(shown.cohorts),
                "retrievable": is_in_effect(shown, today),
                "file_url": file_url(shown.file_path),
            }
        updated = max([document.updated_at, *(item.updated_at for item in versions)])
        return {
            "doc_id": document.doc_id,
            "title": document.title,
            "issuer": document.issuer,
            "group_id": document.group_id,
            "group_name": document.group_name,
            "group_context_enabled": document.group_context_enabled,
            "access_role": document.access_role,
            "context_enabled": document.context_enabled,
            "status": "published",
            "current_version": current,
            "latest_job": jobs.get(document.doc_id),
            "updated_at": format_iso_utc(updated),
        }

    def list_versions(self, connection: DbConnection, doc_id: str) -> dict[str, object]:
        repo = CatalogRepository(connection)
        today = self._today()
        document = repo.find_document(doc_id)
        if document is None:
            connection.commit()
            raise DOC_NOT_FOUND
        versions = repo.list_versions(doc_id)
        connection.commit()
        items = [
            {
                "version": item.version,
                "version_id": item.version_id,
                "effective_date": item.effective_date.isoformat(),
                "expires_on": None if item.expires_on is None else item.expires_on.isoformat(),
                "cohorts": list(item.cohorts),
                "publish_status": item.publish_status,
                "retrievable": item.publish_status == "published" and is_in_effect(item, today),
                "file_hash": item.file_hash,
                "file_url": file_url(item.file_path),
                "job_id": item.job_id,
                "created_at": format_iso_utc(item.created_at),
            }
            for item in versions
        ]
        return {
            "doc_id": document.doc_id,
            "group_id": document.group_id,
            "access_role": document.access_role,
            "context_enabled": document.context_enabled,
            "items": items,
            "total": len(items),
        }

    # ---- sửa metadata -----------------------------------------------------

    def update_document(
        self,
        connection: DbConnection,
        *,
        doc_id: str,
        actor_user_id: str,
        request_id: str,
        payload: DocumentUpdateRequest,
    ) -> dict[str, object]:
        if payload.access_role not in ACCESS_ROLES:
            raise CatalogError(422, "invalid_input", DOC_UPDATE_INVALID)
        repo = CatalogRepository(connection)
        with connection.transaction():
            repo.lock_document(doc_id)
            if repo.find_document(doc_id) is None:
                raise DOC_NOT_FOUND
            if GroupRepository(connection).find(payload.group_id) is None:
                raise CatalogError(422, "invalid_input", DOC_UPDATE_INVALID)
            repo.update_document(
                doc_id,
                group_id=payload.group_id,
                access_role=payload.access_role,
                context_enabled=payload.context_enabled,
            )
            repo.write_audit(
                actor_user_id=actor_user_id,
                action="document.update",
                request_id=request_id,
                detail={
                    "doc_id": doc_id,
                    "group_id": payload.group_id,
                    "access_role": payload.access_role,
                    "context_enabled": payload.context_enabled,
                },
            )
        connection.commit()
        document = repo.find_document(doc_id)
        connection.commit()
        assert document is not None
        return {
            "doc_id": document.doc_id,
            "title": document.title,
            "group_id": document.group_id,
            "group_name": document.group_name,
            "group_context_enabled": document.group_context_enabled,
            "access_role": document.access_role,
            "context_enabled": document.context_enabled,
            "updated_at": format_iso_utc(document.updated_at),
        }

    def update_version(
        self,
        connection: DbConnection,
        *,
        doc_id: str,
        version: str,
        actor_user_id: str,
        request_id: str,
        payload: VersionUpdateRequest,
    ) -> dict[str, object]:
        title = payload.title.strip()
        cohorts = normalize_cohorts(payload.cohorts)
        try:
            effective = parse_iso_date(payload.effective_date)
            expires = None if payload.expires_on is None else parse_iso_date(payload.expires_on)
        except ValueError as exc:
            raise CatalogError(422, "invalid_input", VERSION_UPDATE_INVALID) from exc
        if not title or len(title) > 500 or cohorts is None:
            raise CatalogError(422, "invalid_input", VERSION_UPDATE_INVALID)
        if expires is not None and expires <= effective:
            raise CatalogError(422, "invalid_input", EXPIRY_INVALID)
        repo = CatalogRepository(connection)
        with connection.transaction():
            repo.lock_document(doc_id)
            if repo.find_document(doc_id) is None:
                raise DOC_NOT_FOUND
            current = repo.find_version(doc_id, version)
            if current is None:
                raise VERSION_NOT_FOUND
            if repo.date_conflict(
                doc_id, effective, cohorts, exclude_version_id=current.version_id
            ):
                raise EFFECTIVE_CONFLICT
            repo.update_version(
                current.version_id,
                title=title,
                cohorts=cohorts,
                effective_date=effective,
                expires_on=expires,
            )
            repo.write_audit(
                actor_user_id=actor_user_id,
                action="document.version_update",
                request_id=request_id,
                detail={
                    "doc_id": doc_id,
                    "version": version,
                    "version_id": current.version_id,
                    "title": title,
                    "cohorts": cohorts,
                    "effective_date": effective.isoformat(),
                    "expires_on": None if expires is None else expires.isoformat(),
                },
            )
        connection.commit()
        updated = repo.find_version(doc_id, version)
        connection.commit()
        assert updated is not None
        return {
            "doc_id": doc_id,
            "version": updated.version,
            "version_id": updated.version_id,
            "title": updated.title,
            "cohorts": list(updated.cohorts),
            "effective_date": updated.effective_date.isoformat(),
            "expires_on": None if updated.expires_on is None else updated.expires_on.isoformat(),
            "file_hash": updated.file_hash,
            "file_url": file_url(updated.file_path),
            "updated_at": format_iso_utc(updated.updated_at),
        }

    # ---- xóa vĩnh viễn ----------------------------------------------------

    def delete_document(
        self,
        connection: DbConnection,
        *,
        doc_id: str,
        actor_user_id: str,
        request_id: str,
    ) -> DeleteOutcome:
        """Xóa bản ghi và ghi danh sách dọn trong cùng giao dịch.

        Nguồn mất quyền truy xuất ngay khi giao dịch commit. Dọn tệp, vector
        và BM25 chạy sau theo document_cleanup.
        """
        repo = CatalogRepository(connection)
        with connection.transaction():
            repo.lock_document(doc_id)
            if repo.find_document(doc_id) is None:
                raise DOC_NOT_FOUND
            if repo.has_active_job(doc_id):
                raise DOCUMENT_BUSY
            version_ids, file_paths = repo.delete_document(doc_id)
            repo.write_audit(
                actor_user_id=actor_user_id,
                action="document.delete",
                request_id=request_id,
                detail={"doc_id": doc_id, "version_ids": version_ids},
            )
        connection.commit()
        return DeleteOutcome(doc_id=doc_id, version_ids=version_ids, file_paths=file_paths)
