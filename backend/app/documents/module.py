"""Ghép module tài liệu vào ứng dụng (P2-D, P2-E).

Luồng nạp nền chỉ tạo trong setup và dừng trong teardown. DOCUMENTS_MODULE
phải đứng sau STATS_MODULE trong MODULES vì nó thay dịch vụ thống kê. Parser và
chỉ mục thật dựng từ cấu hình ở app.documents.backends; configure_documents chỉ
để test thay bằng bản giả.
"""

from __future__ import annotations

from fastapi import FastAPI

from app.core.config import Settings
from app.core.modules import AppModule
from app.documents.backends import build_backends
from app.documents.catalog.file_lookup import PostgresUploadedFileCatalog
from app.documents.catalog.service import CatalogService
from app.documents.ingestion.ports import DocumentIndexer, DocumentParser
from app.documents.ingestion.service import IngestionService
from app.documents.ingestion.stats_provider import SqlDocumentStatsProvider
from app.documents.ingestion.worker import IngestionWorker
from app.documents.routes import router
from app.stats.service import StatsService


class DocumentsRuntime:
    """Bản thay thế parser và chỉ mục. Để trống thì dùng bản thật theo cấu hình."""

    def __init__(self) -> None:
        self.parser: DocumentParser | None = None
        self.indexer: DocumentIndexer | None = None


RUNTIME = DocumentsRuntime()


def configure_documents(*, parser: DocumentParser | None, indexer: DocumentIndexer | None) -> None:
    """Dùng cho test hoặc nhúng: thay parser và chỉ mục. None quay về bản thật."""
    RUNTIME.parser = parser
    RUNTIME.indexer = indexer


async def _setup(app: FastAPI) -> None:
    settings: Settings = app.state.settings
    parser, indexer = RUNTIME.parser, RUNTIME.indexer
    if parser is None or indexer is None:
        backends = build_backends(settings)
        parser = parser or backends.parser
        indexer = indexer or backends.indexer
    service = IngestionService(
        temp_dir=settings.temp_dir, uploads_dir=settings.uploads_dir, indexer=indexer
    )
    worker = IngestionWorker(
        pool=app.state.db_pool,
        service=service,
        parser=parser,
        indexer=indexer,
        temp_dir=settings.temp_dir,
        uploads_dir=settings.uploads_dir,
    )
    app.state.catalog_service = CatalogService()
    app.state.uploaded_file_catalog = PostgresUploadedFileCatalog(app.state.db_pool)
    app.state.ingestion_service = service
    app.state.document_indexer = indexer
    app.state.ingestion_worker = worker
    previous: StatsService | None = getattr(app.state, "stats_service", None)
    collectors = previous.collectors if previous is not None else None
    stats = StatsService(collectors=collectors, documents=SqlDocumentStatsProvider())
    stats.collectors.register("ingestions")
    stats.collectors.register("ingestion_errors")
    app.state.stats_service = stats
    worker.start()


async def _teardown(app: FastAPI) -> None:
    worker: IngestionWorker | None = getattr(app.state, "ingestion_worker", None)
    if worker is not None:
        worker.stop()


DOCUMENTS_MODULE = AppModule(name="documents", router=router, setup=_setup, teardown=_teardown)
