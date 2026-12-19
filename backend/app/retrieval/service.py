"""Truy xuất lai: Dense + BM25 cùng tập phiên bản, RRF, đọc chunk, Cross-Encoder (P3-C)."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import replace
from datetime import date
from typing import Protocol

from app.accounts import role_meets
from app.core.db import DbConnection
from app.documents.catalog.models import VersionRecord
from app.documents.catalog.public import eligible_version_ids, read_chunks
from app.documents.catalog.repository import CatalogRepository
from app.documents.catalog.service import file_url
from app.indexing import Bm25Hit, DenseHit
from app.retrieval.fusion import RRF_K, reciprocal_rank_fusion
from app.retrieval.rerank import Reranker
from app.retrieval.types import Candidate, RetrievalResult, Scores

DEFAULT_POOL = 15
SUPPLEMENTAL_POOL = 30
DEFAULT_TOP_K = 5


class DenseSearcher(Protocol):
    def search(
        self, query: str, version_ids: Collection[str], top_k: int = 10
    ) -> list[DenseHit]: ...


class Bm25Searcher(Protocol):
    def search(
        self, query: str, version_ids: Collection[str], top_k: int = 10
    ) -> list[Bm25Hit]: ...


class Retriever:
    """Truy xuất đồng bộ trên kết nối của phía gọi; chạy trong luồng nền của điều phối.

    Quyền và phiên bản do PostgreSQL quyết (`eligible_version_ids`), cả Dense và BM25
    nhận đúng một tập `version_ids`. Sau khi đọc chunk, quyền và cờ context được
    kiểm lại để thay đổi giữa chừng không làm lọt nguồn.
    """

    def __init__(
        self,
        dense: DenseSearcher,
        bm25: Bm25Searcher,
        reranker: Reranker,
        *,
        tau1: float,
        pool_size: int = DEFAULT_POOL,
        supplemental_pool_size: int = SUPPLEMENTAL_POOL,
        rrf_k: int = RRF_K,
    ) -> None:
        if pool_size <= 0 or supplemental_pool_size < pool_size:
            raise ValueError("pool_size phải dương và không lớn hơn supplemental_pool_size")
        self._dense = dense
        self._bm25 = bm25
        self._reranker = reranker
        self._tau1 = tau1
        self._pool_size = pool_size
        self._supplemental_pool_size = supplemental_pool_size
        self._rrf_k = rrf_k

    def retrieve(
        self,
        connection: DbConnection,
        query: str,
        *,
        role: str,
        cohort: str | None,
        top_k: int = DEFAULT_TOP_K,
        supplemental: bool = False,
        today: date | None = None,
    ) -> RetrievalResult:
        if top_k <= 0:
            raise ValueError("top_k phải lớn hơn 0")
        version_ids = eligible_version_ids(connection, role=role, cohort=cohort, today=today)
        if not version_ids:
            return self._result(query, role, cohort, (), [], supplemental)

        pool = self._supplemental_pool_size if supplemental else self._pool_size
        dense_hits = self._dense.search(query, version_ids, top_k=pool)
        bm25_hits = self._bm25.search(query, version_ids, top_k=pool)
        dense_scores = {hit.chunk_id: hit.score for hit in dense_hits}
        bm25_scores = {hit.chunk_id: hit.score for hit in bm25_hits}
        fused = reciprocal_rank_fusion(
            [[hit.chunk_id for hit in dense_hits], [hit.chunk_id for hit in bm25_hits]],
            k=self._rrf_k,
        )
        ordered = sorted(fused, key=lambda chunk_id: (-fused[chunk_id], chunk_id))[:pool]
        hits: list[DenseHit | Bm25Hit] = [*dense_hits, *bm25_hits]
        hit_versions = {hit.chunk_id: hit.version_id for hit in hits}
        candidates = self._load(
            connection,
            ordered,
            version_ids=version_ids,
            hit_versions=hit_versions,
            role=role,
            dense=dense_scores,
            bm25=bm25_scores,
            fused=fused,
        )
        ranked = self._rerank(query, candidates)[:top_k]
        return self._result(query, role, cohort, tuple(version_ids), ranked, supplemental)

    def _load(
        self,
        connection: DbConnection,
        chunk_ids: list[str],
        *,
        version_ids: list[str],
        hit_versions: dict[str, str],
        role: str,
        dense: dict[str, float],
        bm25: dict[str, float],
        fused: dict[str, float],
    ) -> list[tuple[Candidate, float]]:
        if not chunk_ids:
            return []
        allowed = set(version_ids)
        wanted = set(chunk_ids)
        # Chỉ đọc phiên bản có chunk trúng và nằm trong tập quyền.
        to_read = sorted({hit_versions[c] for c in chunk_ids if hit_versions[c] in allowed})
        records = {
            record.chunk_id: record
            for record in read_chunks(connection, to_read)
            if record.chunk_id in wanted
        }
        catalog = CatalogRepository(connection)
        versions: dict[str, VersionRecord | None] = {}
        loaded: list[tuple[Candidate, float]] = []
        for chunk_id in chunk_ids:
            record = records.get(chunk_id)
            if record is None or record.version_id not in allowed:
                continue
            if not (
                record.group_context_enabled
                and record.doc_context_enabled
                and role_meets(role, record.access_role)
            ):
                continue
            if record.version_id not in versions:
                versions[record.version_id] = catalog.find_version_by_id(record.version_id)
            version = versions[record.version_id]
            if version is None:
                continue
            candidate = Candidate(
                chunk_id=record.chunk_id,
                version_id=record.version_id,
                doc_id=record.doc_id,
                version=record.version,
                title=version.title,
                access_role=record.access_role,
                group_context_enabled=record.group_context_enabled,
                doc_context_enabled=record.doc_context_enabled,
                text=record.text,
                page=record.page,
                section=record.section,
                paragraph=record.paragraph,
                effective_date=record.effective_date,
                expires_on=record.expires_on,
                file_url=file_url(version.file_path),
                scores=Scores(
                    dense=dense.get(chunk_id),
                    bm25=bm25.get(chunk_id),
                    rrf=fused[chunk_id],
                    rerank=0.0,
                ),
            )
            loaded.append((candidate, fused[chunk_id]))
        return loaded

    def _rerank(self, query: str, loaded: list[tuple[Candidate, float]]) -> list[Candidate]:
        if not loaded:
            return []
        scores = self._reranker.score(query, [item.text for item, _ in loaded])
        if len(scores) != len(loaded):
            raise ValueError("Reranker trả sai số điểm so với số đoạn")
        scored = [
            replace(item, scores=_with_rerank(item.scores, score))
            for (item, _), score in zip(loaded, scores, strict=True)
        ]
        scored.sort(key=lambda c: (-c.scores.rerank, -c.scores.rrf, c.chunk_id))
        return scored

    def _result(
        self,
        query: str,
        role: str,
        cohort: str | None,
        version_ids: tuple[str, ...],
        candidates: list[Candidate],
        supplemental: bool,
    ) -> RetrievalResult:
        top = candidates[0].scores.rerank if candidates else None
        return RetrievalResult(
            query=query,
            requester_role=role,
            cohort=cohort,
            version_ids=version_ids,
            candidates=tuple(candidates),
            top_score=top,
            supplemental_round_used=supplemental,
            insufficient_evidence=top is None or top < self._tau1,
        )


def _with_rerank(scores: Scores, rerank: float) -> Scores:
    return Scores(dense=scores.dense, bm25=scores.bm25, rrf=scores.rrf, rerank=rerank)


def retrieve(
    connection: DbConnection,
    query: str,
    *,
    retriever: Retriever,
    role: str,
    cohort: str | None,
    top_k: int = DEFAULT_TOP_K,
    supplemental: bool = False,
) -> RetrievalResult:
    """Điểm vào công khai cho điều phối; `supplemental=True` mở rộng số ứng viên."""
    return retriever.retrieve(
        connection, query, role=role, cohort=cohort, top_k=top_k, supplemental=supplemental
    )
