"""Nhận tệp nạp (P2-E.1), tra tác vụ và dọn sau xóa (P2-E.3).

submit chạy một giao dịch dưới khóa advisory theo doc_id nên hai lần nạp
đồng thời của cùng tài liệu được tuần tự hóa. Tệp tạm đã nằm ở temp_dir từ
multipart_reader; service chuyển nó thành `<job_id>.<định dạng>` trong
cùng thư mục để worker tìm lại sau khi khởi động lại.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Sequence
from pathlib import Path

from app.core.db import DbConnection
from app.core.errors import ApiError
from app.core.timestamps import format_iso_utc
from app.documents.catalog.models import CatalogError
from app.documents.catalog.repository import CatalogRepository, GroupRepository, new_id
from app.documents.catalog.service import EFFECTIVE_CONFLICT, file_url
from app.documents.ingestion.models import JobRecord, SubmitResult, UploadedForm
from app.documents.ingestion.multipart_reader import invalid_upload
from app.documents.ingestion.ports import DocumentIndexer
from app.documents.ingestion.repository import JobRepository
from app.documents.ingestion.submission import detect_format, parse_metadata

logger = logging.getLogger(__name__)

VERSION_CONFLICT = ApiError(409, "version_conflict", "Phiên bản đã tồn tại với nội dung tệp khác.")
JOB_NOT_FOUND = ApiError(404, "not_found", "Không tìm thấy tác vụ nạp.")


def job_payload(job: JobRecord, *, chunk_count: int | None = None) -> dict[str, object]:
    """Body GET /documents/jobs/{job_id} theo hợp đồng documents.job_status."""
    body: dict[str, object] = {
        "job_id": job.job_id,
        "status": job.status,
        "queue_position": job.queue_position,
        "doc_id": job.doc_id,
        "version": job.version,
    }
    if job.status == "ready":
        body["version_id"] = job.version_id
        body["chunk_count"] = chunk_count if chunk_count is not None else 0
    if job.status == "failed":
        body["error"] = {"code": job.error_code or "", "message": job.error_message or ""}
    body["requested_at"] = format_iso_utc(job.requested_at)
    body["finished_at"] = None if job.finished_at is None else format_iso_utc(job.finished_at)
    return body


def _accepted(job: JobRecord) -> SubmitResult:
    return SubmitResult(
        202,
        {
            "job_id": job.job_id,
            "status": job.status,
            "queue_position": job.queue_position,
            "doc_id": job.doc_id,
            "version": job.version,
        },
    )


class IngestionService:
    def __init__(self, *, temp_dir: Path, uploads_dir: Path, indexer: DocumentIndexer) -> None:
        self._temp_dir = temp_dir
        self._uploads_dir = uploads_dir
        self._indexer = indexer

    # ---- nhận tệp ---------------------------------------------------------

    def submit(
        self,
        connection: DbConnection,
        *,
        form: UploadedForm,
        actor_user_id: str,
        request_id: str,
    ) -> SubmitResult:
        """Kiểm tra và ghi tác vụ. Luôn dọn tệp tạm của form nếu không dùng đến."""
        try:
            return self._submit(connection, form, actor_user_id, request_id)
        finally:
            if form.file_path is not None:
                form.file_path.unlink(missing_ok=True)

    def _submit(
        self,
        connection: DbConnection,
        form: UploadedForm,
        actor_user_id: str,
        request_id: str,
    ) -> SubmitResult:
        doc_format = detect_format(form)
        meta = parse_metadata(form.fields)
        if form.file_path is None or form.sha256 is None or form.size == 0:
            raise invalid_upload()
        catalog = CatalogRepository(connection)
        jobs = JobRepository(connection)
        with connection.transaction():
            catalog.lock_document(meta.doc_id)
            existing = catalog.find_document(meta.doc_id)
            if existing is None and GroupRepository(connection).find(meta.group_id) is None:
                raise invalid_upload()
            current = catalog.find_version(meta.doc_id, meta.version)
            if current is not None:
                if current.file_hash != form.sha256:
                    raise VERSION_CONFLICT
                job = jobs.find_by_version(current.version_id)
                if job is not None and job.status in {"queued", "processing"}:
                    return _accepted(job)
                if current.publish_status == "published" and job is not None:
                    return SubmitResult(
                        200,
                        {
                            "job_id": job.job_id,
                            "status": "ready",
                            "queue_position": None,
                            "doc_id": current.doc_id,
                            "version": current.version,
                            "version_id": current.version_id,
                            "group_id": current.group_id,
                            "access_role": current.access_role,
                            "context_enabled": current.context_enabled,
                            "effective_date": current.effective_date.isoformat(),
                            "expires_on": None
                            if current.expires_on is None
                            else current.expires_on.isoformat(),
                            "cohorts": list(current.cohorts),
                            "file_url": file_url(current.file_path),
                        },
                    )
                if job is None:
                    raise invalid_upload()
                # Tác vụ failed hoặc ready-nhưng-chưa-công-bố: thử lại với metadata mới.
                if catalog.date_conflict(
                    meta.doc_id,
                    meta.effective_date,
                    meta.cohorts,
                    exclude_version_id=current.version_id,
                ):
                    raise EFFECTIVE_CONFLICT
                catalog.replace_unpublished_version(
                    current.version_id,
                    title=meta.title,
                    issuer=meta.issuer,
                    source_note=meta.source_note,
                    cohorts=meta.cohorts,
                    effective_date=meta.effective_date,
                    expires_on=meta.expires_on,
                    file_hash=form.sha256,
                )
                temp_name = self._stage(form.file_path, job.job_id, doc_format)
                jobs.requeue_failed(job.job_id, requested_by=actor_user_id, temp_path=temp_name)
                catalog.set_document_format(meta.doc_id, doc_format)
                catalog.write_audit(
                    actor_user_id=actor_user_id,
                    action="document.retry",
                    request_id=request_id,
                    detail={"doc_id": meta.doc_id, "version": meta.version, "job_id": job.job_id},
                )
                queued = jobs.find(job.job_id)
                assert queued is not None
                return _accepted(queued)
            if catalog.date_conflict(meta.doc_id, meta.effective_date, meta.cohorts):
                raise EFFECTIVE_CONFLICT
            if existing is None:
                catalog.insert_document(
                    doc_id=meta.doc_id,
                    group_id=meta.group_id,
                    access_role=meta.access_role,
                    context_enabled=meta.context_enabled,
                    doc_format=doc_format,
                    created_by=actor_user_id,
                )
            else:
                catalog.set_document_format(meta.doc_id, doc_format)
            version_id = new_id("ver")
            catalog.insert_version(
                version_id=version_id,
                doc_id=meta.doc_id,
                version=meta.version,
                title=meta.title,
                issuer=meta.issuer,
                source_note=meta.source_note,
                cohorts=meta.cohorts,
                effective_date=meta.effective_date,
                expires_on=meta.expires_on,
                file_hash=form.sha256,
            )
            job_id = jobs.insert(version_id=version_id, requested_by=actor_user_id, temp_path="")
            temp_name = self._stage(form.file_path, job_id, doc_format)
            connection.execute(
                "UPDATE ingestion_jobs SET temp_path = %s WHERE job_id = %s", (temp_name, job_id)
            )
            catalog.write_audit(
                actor_user_id=actor_user_id,
                action="document.upload",
                request_id=request_id,
                detail={
                    "doc_id": meta.doc_id,
                    "version": meta.version,
                    "version_id": version_id,
                    "job_id": job_id,
                    "file_hash": form.sha256,
                },
            )
            queued = jobs.find(job_id)
            assert queued is not None
            return _accepted(queued)

    def _stage(self, source: Path, job_id: str, doc_format: str) -> str:
        """Đổi tên tệp tạm thành tên theo job; trả tên tệp tương đối trong temp_dir."""
        name = f"{job_id}.{doc_format}"
        os.replace(source, self._temp_dir / name)
        return name

    # ---- tra tác vụ -------------------------------------------------------

    def job_status(self, connection: DbConnection, job_id: str) -> dict[str, object]:
        jobs = JobRepository(connection)
        job = jobs.find(job_id)
        if job is None:
            connection.commit()
            raise JOB_NOT_FOUND
        count = (
            CatalogRepository(connection).count_chunks(job.version_id)
            if job.status == "ready"
            else None
        )
        connection.commit()
        return job_payload(job, chunk_count=count)

    # ---- dọn sau xóa ------------------------------------------------------

    def run_cleanup(self, connection: DbConnection) -> int:
        """Dọn tệp, vector và BM25 theo document_cleanup. Trả số mục đã dọn xong."""
        repo = CatalogRepository(connection)
        pending = repo.pending_cleanup()
        connection.commit()
        done = 0
        for cleanup_id, version_ids, paths in pending:
            try:
                self._indexer.remove_versions(version_ids)
                self._remove_files(paths)
            except Exception:
                logger.exception("Dọn tài liệu đã xóa thất bại, sẽ thử lại: %s", cleanup_id)
                continue
            repo.finish_cleanup(cleanup_id)
            connection.commit()
            done += 1
        return done

    def _remove_files(self, paths: Sequence[str]) -> None:
        for path in paths:
            if path.startswith("tmp:"):
                base, relative = self._temp_dir, path.removeprefix("tmp:")
            else:
                base, relative = self._uploads_dir, path
            target = (base / relative).resolve()
            if not target.is_relative_to(base.resolve()):
                logger.warning("Bỏ qua đường dẫn dọn ngoài thư mục cho phép: %s", relative)
                continue
            target.unlink(missing_ok=True)


def to_api_error(error: CatalogError) -> ApiError:
    return ApiError(error.status_code, error.code, error.message)
