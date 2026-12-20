"""Truy xuất lai trên PostgreSQL thật và chỉ mục giả lập: quyền, khóa, phiên bản, RRF."""

from __future__ import annotations

import json
from collections.abc import Collection
from datetime import timedelta
from pathlib import Path

import pytest

from app.indexing import Bm25Hit, DenseHit
from app.retrieval import LexicalFakeReranker, Retriever, reciprocal_rank_fusion, retrieve
from app.stats.vietnam_day import vietnam_today
from tests.retrieval.conftest import Corpus, make_retriever

CONTRACT = Path(__file__).resolve().parents[3] / "contracts/chat/internal/retrieval_result.json"

DIEM = "Điều kiện tốt nghiệp cần tích lũy đủ 120 tín chỉ và chuẩn ngoại ngữ."
HOC_PHI = "Mức học phí là 1.200.000 đồng mỗi tín chỉ."
SO_HIEU = "Quyết định 123/QĐ-HV quy định về học bổng khuyến khích."


def ids(result: object) -> list[str]:
    return [c.chunk_id for c in result.candidates]  # type: ignore[attr-defined]


def test_finds_document_number_and_fills_contract_fields(corpus: Corpus) -> None:
    corpus.document("doc1")
    corpus.version("doc1", "1", [SO_HIEU, HOC_PHI], title="Quy chế mẫu")
    retriever = make_retriever(corpus)

    result = retrieve(
        corpus.connection, "123/QĐ-HV", retriever=retriever, role="student", cohort=None
    )

    assert ids(result)[0] == "chk_doc1_1_0"
    top = result.candidates[0]
    assert top.title == "Quy chế mẫu"
    assert top.file_url == "/uploads/mau.pdf"
    assert top.location == {"page": 1, "section": "Điều 1", "paragraph": 2}
    assert top.scores.bm25 is not None and top.scores.rrf > 0
    assert result.top_score == top.scores.rerank
    assert not result.insufficient_evidence
    assert result.version_ids == ("ver_doc1_1",)


def test_payload_matches_contract_keys(corpus: Corpus) -> None:
    corpus.document("doc1")
    corpus.version("doc1", "1", [DIEM])
    result = make_retriever(corpus).retrieve(
        corpus.connection, "tốt nghiệp tín chỉ", role="student", cohort=None
    )
    example = json.loads(CONTRACT.read_text(encoding="utf-8"))["examples"][0]["value"]

    payload = result.as_payload()

    assert set(payload) == set(example)
    assert set(payload["candidates"][0]) == set(example["candidates"][0])
    assert set(payload["candidates"][0]["scores"]) == {"dense", "bm25", "rrf", "rerank"}
    assert "text" not in payload["candidates"][0]


def test_student_cannot_see_lecturer_document_but_lecturer_and_admin_can(corpus: Corpus) -> None:
    corpus.document("sv", access_role="student")
    corpus.version("sv", "1", ["Học phí sinh viên đóng theo tín chỉ."])
    corpus.document("gv", access_role="lecturer")
    corpus.version("gv", "1", ["Học phí giảng viên thỉnh giảng theo giờ."])
    corpus.document("ad", access_role="admin")
    corpus.version("ad", "1", ["Học phí nội bộ quản trị theo quý."])
    retriever = make_retriever(corpus)

    def docs(role: str) -> set[str]:
        found = retriever.retrieve(corpus.connection, "học phí", role=role, cohort=None)
        return {c.doc_id for c in found.candidates}

    assert docs("student") == {"sv"}
    assert docs("lecturer") == {"sv", "gv"}
    assert docs("admin") == {"sv", "gv", "ad"}


def test_cohort_scoped_version_only_for_that_cohort(corpus: Corpus) -> None:
    corpus.document("doc1")
    corpus.version("doc1", "chung", ["Chuẩn đầu ra chung cho mọi khóa."])
    corpus.version(
        "doc1",
        "k22",
        ["Chuẩn đầu ra riêng cho khóa 2022."],
        cohorts=("K2022",),
        effective=vietnam_today() - timedelta(days=1),
    )
    retriever = make_retriever(corpus)

    k22 = retriever.retrieve(corpus.connection, "chuẩn đầu ra", role="student", cohort="K2022")
    k23 = retriever.retrieve(corpus.connection, "chuẩn đầu ra", role="student", cohort="K2023")
    none = retriever.retrieve(corpus.connection, "chuẩn đầu ra", role="student", cohort=None)

    assert {c.version for c in k22.candidates} == {"k22"}
    assert {c.version for c in k23.candidates} == {"chung"}
    assert {c.version for c in none.candidates} == {"chung"}


def test_unpublished_expired_and_disabled_context_are_excluded(corpus: Corpus) -> None:
    today = vietnam_today()
    corpus.document("ok")
    corpus.version("ok", "1", ["Quy định thi cuối kỳ hợp lệ."])
    corpus.document("pending")
    corpus.version("pending", "1", ["Quy định thi chưa công bố."], status="pending")
    corpus.document("old")
    corpus.version(
        "old",
        "1",
        ["Quy định thi đã hết hạn."],
        effective=today - timedelta(days=30),
        expires=today - timedelta(days=1),
    )
    corpus.document("offdoc", context=False)
    corpus.version("offdoc", "1", ["Quy định thi bị tắt context tài liệu."])
    corpus.document("offgrp", group="tat", group_context=False)
    corpus.version("offgrp", "1", ["Quy định thi bị tắt context nhóm."])
    retriever = make_retriever(corpus)

    result = retriever.retrieve(corpus.connection, "quy định thi", role="admin", cohort=None)

    assert {c.doc_id for c in result.candidates} == {"ok"}
    assert result.version_ids == ("ver_ok_1",)


class SpyDense:
    def __init__(self, hits: list[DenseHit] | None = None) -> None:
        self.calls: list[tuple[list[str], int]] = []
        self._hits = hits or []

    def search(self, query: str, version_ids: Collection[str], top_k: int = 10) -> list[DenseHit]:
        self.calls.append((sorted(version_ids), top_k))
        return self._hits


class SpyBm25:
    def __init__(self, hits: list[Bm25Hit] | None = None) -> None:
        self.calls: list[tuple[list[str], int]] = []
        self._hits = hits or []

    def search(self, query: str, version_ids: Collection[str], top_k: int = 10) -> list[Bm25Hit]:
        self.calls.append((sorted(version_ids), top_k))
        return self._hits


def test_empty_scope_skips_search_and_is_insufficient(corpus: Corpus) -> None:
    corpus.document("gv", access_role="lecturer")
    corpus.version("gv", "1", ["Tài liệu giảng viên."])
    dense, bm25 = SpyDense(), SpyBm25()
    retriever = Retriever(dense, bm25, LexicalFakeReranker(), tau1=0.5)

    result = retriever.retrieve(corpus.connection, "tài liệu", role="student", cohort="K2022")

    assert dense.calls == [] and bm25.calls == []
    assert result.version_ids == ()
    assert result.candidates == ()
    assert result.top_score is None
    assert result.insufficient_evidence
    assert result.as_payload()["version_ids"] == []


def test_dense_and_bm25_receive_the_same_version_set(corpus: Corpus) -> None:
    corpus.document("a")
    corpus.version("a", "1", ["Nội dung A."])
    corpus.document("b")
    corpus.version("b", "1", ["Nội dung B."])
    dense, bm25 = SpyDense(), SpyBm25()
    retriever = Retriever(dense, bm25, LexicalFakeReranker(), tau1=0.5)

    retriever.retrieve(corpus.connection, "nội dung", role="student", cohort=None)

    assert dense.calls[0][0] == bm25.calls[0][0] == ["ver_a_1", "ver_b_1"]


def test_supplemental_widens_pool_but_keeps_scope(corpus: Corpus) -> None:
    corpus.document("sv")
    corpus.version("sv", "1", ["Nội dung dành cho sinh viên."])
    corpus.document("gv", access_role="lecturer")
    corpus.version("gv", "1", ["Nội dung dành cho giảng viên."])
    dense, bm25 = SpyDense(), SpyBm25()
    retriever = Retriever(
        dense, bm25, LexicalFakeReranker(), tau1=0.5, pool_size=12, supplemental_pool_size=30
    )

    first = retriever.retrieve(corpus.connection, "nội dung", role="student", cohort=None)
    second = retriever.retrieve(
        corpus.connection, "nội dung", role="student", cohort=None, supplemental=True
    )

    assert dense.calls[0] == (["ver_sv_1"], 12)
    assert dense.calls[1] == (["ver_sv_1"], 30)
    assert bm25.calls[1][0] == ["ver_sv_1"]
    assert not first.supplemental_round_used
    assert second.supplemental_round_used


def test_chunk_outside_scope_returned_by_index_is_dropped(corpus: Corpus) -> None:
    corpus.document("sv")
    corpus.version("sv", "1", ["Nội dung dành cho sinh viên."])
    corpus.document("gv", access_role="lecturer")
    corpus.version("gv", "1", ["Nội dung dành cho giảng viên."])
    leaked = [DenseHit("chk_gv_1_0", "ver_gv_1", 0.99), DenseHit("chk_sv_1_0", "ver_sv_1", 0.5)]
    retriever = Retriever(
        SpyDense(leaked),
        SpyBm25([Bm25Hit("chk_gv_1_0", "ver_gv_1", 9.0)]),
        LexicalFakeReranker(),
        tau1=0.0,
    )

    result = retriever.retrieve(corpus.connection, "nội dung", role="student", cohort=None)

    assert ids(result) == ["chk_sv_1_0"]


def test_insufficient_evidence_follows_tau1(corpus: Corpus) -> None:
    corpus.document("doc1")
    corpus.version("doc1", "1", [DIEM])
    dense, bm25 = corpus.index_all()
    reranker = LexicalFakeReranker()
    low = Retriever(dense, bm25, reranker, tau1=0.99).retrieve(
        corpus.connection, "tốt nghiệp bao nhiêu tiền thuê nhà", role="student", cohort=None
    )
    high = Retriever(dense, bm25, reranker, tau1=0.1).retrieve(
        corpus.connection, "tốt nghiệp tín chỉ", role="student", cohort=None
    )

    assert low.insufficient_evidence and low.top_score is not None
    assert not high.insufficient_evidence


def test_top_k_limits_and_orders_by_rerank(corpus: Corpus) -> None:
    corpus.document("doc1")
    corpus.version("doc1", "1", [HOC_PHI, DIEM, SO_HIEU, "Học phí 1.200.000 đồng học phí."])
    retriever = make_retriever(corpus)

    result = retriever.retrieve(
        corpus.connection, "học phí đồng", role="student", cohort=None, top_k=2
    )

    assert len(result.candidates) == 2
    scores = [c.scores.rerank for c in result.candidates]
    assert scores == sorted(scores, reverse=True)
    assert result.top_score == scores[0]


def test_rejects_non_positive_top_k(corpus: Corpus) -> None:
    corpus.document("doc1")
    corpus.version("doc1", "1", [DIEM])
    with pytest.raises(ValueError):
        make_retriever(corpus).retrieve(
            corpus.connection, "x", role="student", cohort=None, top_k=0
        )


def test_rrf_rewards_chunks_found_by_both_rankings() -> None:
    fused = reciprocal_rank_fusion([["a", "b", "c"], ["c", "a", "d"]], k=60)

    assert fused["a"] > fused["b"]
    assert fused["a"] > fused["d"]
    assert fused["c"] == pytest.approx(1 / 63 + 1 / 61)
    assert max(fused, key=lambda k: fused[k]) == "a"
