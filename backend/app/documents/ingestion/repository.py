"""Truy vấn hàng chờ nạp (ingestion_jobs). Service mở giao dịch quanh lời gọi."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from psycopg.rows import dict_row

from app.core.db import DbConnection
from app.documents.catalog.repository import QUEUE_POSITION_SQL
from app.documents.ingestion.models import JobRecord

_JOB_SELECT = f"""
    SELECT j.job_id, j.version_id, v.doc_id, v.version, j.status, j.requested_at,
           j.finished_at, j.error_code, j.error_message, j.temp_path,
           {QUEUE_POSITION_SQL} AS queue_position
    FROM ingestion_jobs j
    JOIN document_versions v ON v.version_id = j.version_id
"""


def _job(row: dict[str, Any]) -> JobRecord:
    return JobRecord(
        job_id=row["job_id"],
        version_id=row["version_id"],
        doc_id=row["doc_id"],
        version=row["version"],
        status=row["status"],
        requested_at=row["requested_at"],
        finished_at=row["finished_at"],
        error_code=row["error_code"],
        error_message=row["error_message"],
        temp_path=row["temp_path"],
        queue_position=row["queue_position"],
    )


class JobRepository:
    def __init__(self, connection: DbConnection) -> None:
        self._connection = connection

    def find(self, job_id: str) -> JobRecord | None:
        with self._connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(_JOB_SELECT + " WHERE j.job_id = %s", (job_id,))
            row = cursor.fetchone()
        return None if row is None else _job(row)

    def find_by_version(self, version_id: str) -> JobRecord | None:
        with self._connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(_JOB_SELECT + " WHERE j.version_id = %s", (version_id,))
            row = cursor.fetchone()
        return None if row is None else _job(row)

    def insert(self, *, version_id: str, requested_by: str | None, temp_path: str) -> str:
        job_id = f"job_{uuid4().hex}"
        self._connection.execute(
            """
            INSERT INTO ingestion_jobs (job_id, version_id, requested_by, temp_path)
            VALUES (%s, %s, %s, %s)
            """,
            (job_id, version_id, requested_by, temp_path),
        )
        return job_id

    def requeue_failed(self, job_id: str, *, requested_by: str | None, temp_path: str) -> None:
        """Thử lại tác vụ lỗi: giữ job_id, vào cuối hàng chờ, xóa dấu vết lỗi cũ."""
        self._connection.execute(
            """
            UPDATE ingestion_jobs
            SET status = 'queued', requested_at = clock_timestamp(), started_at = NULL,
                finished_at = NULL, error_code = NULL, error_message = NULL,
                requested_by = %s, temp_path = %s
            WHERE job_id = %s AND status = 'failed'
            """,
            (requested_by, temp_path, job_id),
        )

    def claim_next(self) -> JobRecord | None:
        """Chuyển tác vụ queued cũ nhất sang processing trong giao dịch của người gọi."""
        row = self._connection.execute(
            """
            SELECT job_id FROM ingestion_jobs
            WHERE status = 'queued'
            ORDER BY requested_at, job_id
            FOR UPDATE SKIP LOCKED
            LIMIT 1
            """
        ).fetchone()
        if row is None:
            return None
        self._connection.execute(
            "UPDATE ingestion_jobs SET status = 'processing', started_at = now() WHERE job_id = %s",
            (row[0],),
        )
        return self.find(str(row[0]))

    def requeue_processing(self) -> int:
        """Khởi động lại: tác vụ processing mồ côi về queued, giữ job_id và requested_at."""
        cursor = self._connection.execute(
            "UPDATE ingestion_jobs SET status = 'queued', started_at = NULL"
            " WHERE status = 'processing'"
        )
        return cursor.rowcount

    def mark_ready(self, job_id: str) -> None:
        self._connection.execute(
            "UPDATE ingestion_jobs SET status = 'ready', finished_at = now(), temp_path = NULL,"
            " error_code = NULL, error_message = NULL WHERE job_id = %s",
            (job_id,),
        )

    def mark_failed(self, job_id: str, code: str, message: str) -> None:
        self._connection.execute(
            "UPDATE ingestion_jobs SET status = 'failed', finished_at = now(), temp_path = NULL,"
            " error_code = %s, error_message = %s WHERE job_id = %s",
            (code, message, job_id),
        )

    def has_queued(self) -> bool:
        row = self._connection.execute(
            "SELECT 1 FROM ingestion_jobs WHERE status = 'queued' LIMIT 1"
        ).fetchone()
        return row is not None
