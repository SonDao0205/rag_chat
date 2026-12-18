"""Ghép module tài liệu vào ứng dụng (P2-D, P2-E).

Luồng nạp nền chỉ tạo trong setup và dừng trong teardown. Cách thêm vào
app: đặt DOCUMENTS_MODULE sau STATS_MODULE trong app.core.modules.MODULES.
Parser và chỉ mục của W1 gắn qua configure_documents trước khi tạo app;
mặc định là bản chưa cấu hình, tác vụ nạp sẽ failed rõ ràng.
"""

from __future__ import annotations

from fastapi import FastAPI

from app.core.config import Settings
from app.core.modules import AppModule
from app.documents.catalog.service import CatalogService
from app.documents.ingestion.ports import (
    DocumentIndexer,
    DocumentParser,
    UnconfiguredIndexer,
    UnconfiguredParser,
)
from app.documents.ingestion.service import IngestionService
from app.documents.ingestion.stats_provider import SqlDocumentStatsProvider
from app.documents.ingestion.worker import IngestionWorker
from app.documents.routes import router
from app.stats.service import StatsService


class DocumentsRuntime:
    """Parser và chỉ mục dùng khi setup. Thay bằng adapter thật của W1 khi ghép."""

    def __init__(self) -> None:
        self.parser: DocumentParser = UnconfiguredParser()
        self.indexer: DocumentIndexer = UnconfiguredIndexer()


RUNTIME = DocumentsRuntime()


def configure_documents(*, parser: DocumentParser, indexer: DocumentIndexer) -> None:
    RUNTIME.parser = parser
    RUNTIME.indexer = indexer


async def _setup(app: FastAPI) -> None:
    settings: Settings = app.state.settings
    indexer = RUNTIME.indexer
    service = IngestionService(
        temp_dir=settings.temp_dir, uploads_dir=settings.uploads_dir, indexer=indexer
    )
    worker = IngestionWorker(
        pool=app.state.db_pool,
        service=service,
        parser=RUNTIME.parser,
        indexer=indexer,
        temp_dir=settings.temp_dir,
        uploads_dir=settings.uploads_dir,
    )
    app.state.catalog_service = CatalogService()
    app.state.ingestion_service = service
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
