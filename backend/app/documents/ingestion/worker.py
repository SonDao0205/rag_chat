"""Luồng nạp nền duy nhất (P2-E.2) và phục hồi khi khởi động (P2-E.3).

Luồng lấy tác vụ queued cũ nhất, chuyển sang processing bằng giao dịch
(FOR UPDATE SKIP LOCKED), parse, ghi chunk rồi lập chỉ mục. Chỉ khi chỉ
mục xác nhận xong mới chuyển tệp vào uploads/, đặt publish_status=published
và job ready trong một giao dịch. Lỗi ở bước nào cũng để các phiên bản đã
công bố khác nguyên vẹn vì chunk, vector đều gắn với version_id riêng.
chunk_id sinh từ (version_id, chunk_index) nên chạy lại không ghi trùng.
Luồng chỉ tạo trong start(), do AppModule.setup gọi; phục hồi chạy ở đầu luồng.
"""

from __future__ import annotations

import hashlib
import logging
import os
import threading
from pathlib import Path

from psycopg_pool import ConnectionPool

from app.documents.catalog.repository import CatalogRepository
from app.documents.ingestion.models import JobRecord
from app.documents.ingestion.ports import (
    DocumentIndexer,
    DocumentParser,
    IndexableChunk,
    IndexingError,
    ParsedChunk,
    ParseError,
)
from app.documents.ingestion.repository import JobRepository
from app.documents.ingestion.service import IngestionService
from app.stats.repository import increment_metric
from app.stats.vietnam_day import vietnam_today

logger = logging.getLogger(__name__)

POLL_SECONDS = 1.0
BOOTSTRAP_WAIT_SECONDS = 1.0
SOURCE_MISSING = ("source_missing", "Tệp nguồn của tác vụ nạp không còn.")
INDEX_FAILED = ("index_failed", "Không lập được chỉ mục cho phiên bản này.")
INTERNAL_FAILED = ("ingestion_failed", "Nạp tài liệu thất bại do lỗi nội bộ.")


def stable_chunk_id(version_id: str, chunk_index: int) -> str:
    digest = hashlib.sha256(f"{version_id}:{chunk_index}".encode()).hexdigest()
    return f"chk_{digest[:32]}"


class IngestionWorker:
    def __init__(
        self,
        *,
        pool: ConnectionPool,
        service: IngestionService,
        parser: DocumentParser,
        indexer: DocumentIndexer,
        temp_dir: Path,
        uploads_dir: Path,
    ) -> None:
        self._pool = pool
        self._service = service
        self._parser = parser
        self._indexer = indexer
        self._temp_dir = temp_dir
        self._uploads_dir = uploads_dir
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._ready = False

    # ---- vòng đời luồng ---------------------------------------------------

    def start(self) -> None:
        if self._thread is not None:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="documents-ingestion", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        thread, self._thread = self._thread, None
        if thread is not None:
            thread.join(timeout=30)

    def notify(self) -> None:
        self._wake.set()

    def _bootstrap(self) -> None:
        """Phục hồi tác vụ dở và dựng lại chỉ mục trong bộ nhớ.

        Khi PostgreSQL chưa sẵn sàng, ứng dụng vẫn khởi động (/health báo
        unavailable) và luồng nạp thử lại sau mỗi chu kỳ thay vì làm hỏng lifespan.
        """
        try:
            self._pool.wait(timeout=BOOTSTRAP_WAIT_SECONDS)
            self.recover()
            self._indexer.restore(self._pool)
        except Exception:
            logger.exception("Phục hồi hàng chờ nạp chưa xong, sẽ thử lại")
            self._ready = False
        else:
            self._ready = True

    def _run(self) -> None:
        while not self._stop.is_set():
            if not self._ready:
                self._bootstrap()
                if not self._ready:
                    self._stop.wait(POLL_SECONDS)
                    continue
            try:
                worked = self.run_once()
            except Exception:
                logger.exception("Luồng nạp gặp lỗi ngoài dự kiến")
                worked = False
            if not worked:
                self._wake.wait(POLL_SECONDS)
                self._wake.clear()

    # ---- phục hồi ---------------------------------------------------------

    def recover(self) -> None:
        """Đưa tác vụ processing về queued, đánh dấu failed nếu tệp mất, dọn phần dở."""
        with self._pool.connection() as connection:
            jobs = JobRepository(connection)
            jobs.requeue_processing()
            rows = connection.execute(
                "SELECT j.job_id, j.version_id FROM ingestion_jobs j"
                " WHERE j.status = 'queued' ORDER BY j.requested_at, j.job_id"
            ).fetchall()
            for job_id, version_id in rows:
                job = jobs.find(str(job_id))
                assert job is not None
                if self._locate_source(job) is None:
                    jobs.mark_failed(job.job_id, *SOURCE_MISSING)
                    increment_metric(
                        connection, stat_date=vietnam_today(), metric="ingestion_errors"
                    )
                    logger.warning("Tác vụ %s mất tệp nguồn (%s)", job.job_id, version_id)
        with self._pool.connection() as connection:
            self._service.run_cleanup(connection)

    def _locate_source(self, job: JobRecord) -> Path | None:
        if job.temp_path:
            temp = self._temp_dir / job.temp_path
            if temp.is_file():
                return temp
        for candidate in self._uploads_dir.glob(f"{job.version_id}.*"):
            if candidate.is_file():
                return candidate
        return None

    # ---- xử lý ------------------------------------------------------------

    def run_once(self) -> bool:
        """Xử lý tối đa một tác vụ. Trả True nếu đã lấy được tác vụ."""
        with self._pool.connection() as connection:
            job = JobRepository(connection).claim_next()
        if job is None:
            return False
        self._process(job)
        return True

    def _process(self, job: JobRecord) -> None:
        source = self._locate_source(job)
        if source is None:
            self._fail(job, *SOURCE_MISSING)
            return
        try:
            doc_format = source.suffix.lstrip(".")
            parsed = list(self._parser.parse(source, doc_format))
        except ParseError as error:
            self._fail(job, error.code, error.message)
            return
        except Exception:
            logger.exception("Parser lỗi ở tác vụ %s", job.job_id)
            self._fail(job, *INTERNAL_FAILED)
            return
        if not parsed or not any(item.text.strip() for item in parsed):
            self._fail(job, "no_extractable_text", "Tệp không có văn bản đọc được.")
            return
        try:
            self._store_chunks(job, parsed)
            self._indexer.index_version(job.version_id, self._indexable(job, parsed))
        except IndexingError:
            logger.exception("Lập chỉ mục lỗi ở tác vụ %s", job.job_id)
            self._fail(job, *INDEX_FAILED)
            return
        except Exception:
            logger.exception("Nạp lỗi ở tác vụ %s", job.job_id)
            self._fail(job, *INTERNAL_FAILED)
            return
        try:
            self._publish(job, source)
        except Exception:
            logger.exception("Công bố lỗi ở tác vụ %s", job.job_id)
            self._fail(job, *INTERNAL_FAILED)

    @staticmethod
    def _indexable(job: JobRecord, parsed: list[ParsedChunk]) -> list[IndexableChunk]:
        return [
            IndexableChunk(
                chunk_id=stable_chunk_id(job.version_id, index), chunk_index=index, text=item.text
            )
            for index, item in enumerate(parsed)
        ]

    def _store_chunks(self, job: JobRecord, parsed: list[ParsedChunk]) -> None:
        rows = [
            {
                "chunk_id": stable_chunk_id(job.version_id, index),
                "chunk_index": index,
                "text": item.text,
                "page": item.page,
                "section": item.section,
                "paragraph": item.paragraph,
                "token_count": item.token_count,
                "table": item.table,
            }
            for index, item in enumerate(parsed)
        ]
        with self._pool.connection() as connection:
            CatalogRepository(connection).replace_chunks(job.version_id, rows)

    def _publish(self, job: JobRecord, source: Path) -> None:
        """Chuyển tệp vào uploads/ rồi công bố bản và job ready trong một giao dịch."""
        relative = f"{job.version_id}.{source.suffix.lstrip('.')}"
        target = self._uploads_dir / relative
        moved = False
        if source != target:
            os.replace(source, target)
            moved = True
        try:
            with self._pool.connection() as connection:
                connection.execute(
                    "UPDATE document_versions SET publish_status = 'published',"
                    " file_path = %s, updated_at = now() WHERE version_id = %s",
                    (relative, job.version_id),
                )
                JobRepository(connection).mark_ready(job.job_id)
                increment_metric(connection, stat_date=vietnam_today(), metric="ingestions")
        except Exception:
            if moved:
                os.replace(target, source)
            raise

    def _fail(self, job: JobRecord, code: str, message: str) -> None:
        """Ghi failed, gỡ chunk và vector dở của bản này. Bản đã công bố khác không bị chạm."""
        try:
            self._indexer.discard_version(job.version_id)
        except Exception:
            logger.exception("Gỡ chỉ mục dở thất bại ở tác vụ %s", job.job_id)
        with self._pool.connection() as connection:
            CatalogRepository(connection).delete_chunks(job.version_id)
            JobRepository(connection).mark_failed(job.job_id, code, message)
            increment_metric(connection, stat_date=vietnam_today(), metric="ingestion_errors")
        if job.temp_path:
            (self._temp_dir / job.temp_path).unlink(missing_ok=True)
