"""Ghép module hỏi đáp vào ứng dụng (P3).

CHAT_MODULE phải đứng sau DOCUMENTS_MODULE: nó dùng chung chỉ mục Dense và BM25 mà
module tài liệu dựng (app.state.document_indexer) và đăng ký bộ đếm vào dịch vụ thống kê
mà module đó đã thay. Mô hình, Cross-Encoder và chỉ mục thật dựng từ cấu hình;
configure_chat chỉ để test thay bản giả.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from typing import Final

from fastapi import FastAPI

from app.chat import api
from app.chat.backends import (
    ClarificationAdapter,
    GeneratorAdapter,
    ModelBridge,
    PlannerAdapter,
    RetrieverAdapter,
    UnavailableRetriever,
    ValidatorAdapter,
)
from app.chat.clarification import ClarificationService
from app.chat.db import DbRunner
from app.chat.generation import Generator
from app.chat.orchestrator import ChatOrchestrator
from app.chat.ports import Retriever as RetrieverPort
from app.chat.source_access import CatalogSourceAccess
from app.chat.stats import register_question_collector
from app.chat.throttle import ChatRateLimiter
from app.chat.verification import Validator
from app.core.config import Settings
from app.core.modules import AppModule
from app.core.timestamps import utc_now
from app.models import HttpModelClient, ModelClient, mask_pii
from app.retrieval import CrossEncoderReranker, Reranker, Retriever

logger = logging.getLogger(__name__)

RERANKER_MODEL: Final = "BAAI/bge-reranker-v2-m3"
CLEANUP_INTERVAL_SECONDS: Final = 3600.0
GENERATOR_LABEL_FALLBACK: Final = "generator"


class _Pii:
    def scrub(self, text: str) -> str:
        return mask_pii(text)


class ChatRuntime:
    """Bản thay mô hình và Cross-Encoder. Để trống thì dùng bản thật theo cấu hình."""

    def __init__(self) -> None:
        self.model: ModelClient | None = None
        self.reranker: Reranker | None = None


RUNTIME = ChatRuntime()


def configure_chat(*, model: ModelClient | None, reranker: Reranker | None) -> None:
    """Dùng cho test hoặc nhúng: thay mô hình và reranker. None quay về bản thật."""
    RUNTIME.model = model
    RUNTIME.reranker = reranker


def _retriever(app: FastAPI, settings: Settings, db: DbRunner) -> RetrieverPort:
    indexer = getattr(app.state, "document_indexer", None)
    dense = getattr(indexer, "dense", None)
    bm25 = getattr(indexer, "bm25", None)
    if dense is None or bm25 is None:
        logger.warning("Chỉ mục tài liệu không có Dense/BM25, hỏi đáp sẽ trả 503.")
        return UnavailableRetriever()
    reranker = RUNTIME.reranker or CrossEncoderReranker(RERANKER_MODEL)
    return RetrieverAdapter(
        Retriever(dense, bm25, reranker, tau1=settings.retrieval_tau1),
        db,
    )


async def _cleanup_loop(
    app: FastAPI, service: ChatOrchestrator, clarifications: ClarificationService
) -> None:
    db: DbRunner = service.db
    while True:
        try:
            await db.run(lambda c: service.sessions.purge_expired(c, utc_now()))
            await db.run(clarifications.cleanup_expired)
        except Exception as error:
            logger.warning("Dọn lịch sử hỏi đáp lỗi: %s", type(error).__name__)
        await asyncio.sleep(CLEANUP_INTERVAL_SECONDS)


async def _setup(app: FastAPI) -> None:
    settings: Settings = app.state.settings
    db = DbRunner(app.state.db_pool, app.state.thread_pool)
    client = RUNTIME.model or HttpModelClient(settings)
    bridge = ModelBridge(client)
    clarification_service = ClarificationService(ttl_minutes=settings.clarification_ttl_minutes)
    service = ChatOrchestrator(
        planner=PlannerAdapter(client),
        retriever=_retriever(app, settings, db),
        generator=GeneratorAdapter(
            Generator(bridge, model_label=settings.generator_model or GENERATOR_LABEL_FALLBACK)
        ),
        validator=ValidatorAdapter(Validator(bridge, threshold=settings.validator_tau2)),
        clarifications=ClarificationAdapter(clarification_service, db),
        pii=_Pii(),
        source_access=CatalogSourceAccess(),
        db=db,
        rate_limiter=ChatRateLimiter(per_minute=settings.chat_rate_limit_per_minute),
        deadline_seconds=settings.chat_deadline_seconds,
        daily_quota=settings.chat_daily_quota,
        retention_days=settings.chat_history_retention_days,
    )
    app.state.chat_service = service
    register_question_collector(app.state.stats_service.collectors)
    app.state.chat_cleanup_task = asyncio.create_task(
        _cleanup_loop(app, service, clarification_service)
    )


async def _teardown(app: FastAPI) -> None:
    task: asyncio.Task[None] | None = getattr(app.state, "chat_cleanup_task", None)
    if task is not None:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


CHAT_MODULE = AppModule(name="chat", router=api.router, setup=_setup, teardown=_teardown)
