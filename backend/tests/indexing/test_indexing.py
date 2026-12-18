"""Test P2-C: tokenizer, Dense (ChromaDB), BM25 và hoán đổi snapshot."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

import pytest

from app.indexing import (
    Bm25Index,
    DenseIndex,
    EmbeddingMismatchError,
    HashingEmbedder,
    tokenize,
)


@dataclass(frozen=True)
class Row:
    chunk_id: str
    version_id: str
    text: str


ROWS = [
    Row("c1", "v_old", "Sinh viên cần tích lũy đủ 150 tín chỉ theo Quyết định 123/QĐ-HV."),
    Row("c2", "v_new", "Sinh viên cần tích lũy đủ 145 tín chỉ theo Quyết định 456/QĐ-HV."),
    Row("c3", "v_fee", "Học phí ngành Kế toán là 1.100.000 đồng/tín chỉ."),
    Row("c4", "v_other", "Lịch thi học kỳ được thông báo trước hai tuần."),
]


def test_tokenizer_keeps_document_numbers_whole() -> None:
    tokens = tokenize("Theo Quyết định 123/QĐ-HV và 21/2021/TT-BGDĐT, mức 1.200.000 đồng.")
    assert "123/qđ-hv" in tokens
    assert "21/2021/tt-bgdđt" in tokens
    assert "1.200.000" in tokens
    assert "123" not in tokens and "qđ" not in tokens


def test_tokenizer_nfc_lowercase_and_diacritics() -> None:
    import unicodedata

    decomposed = unicodedata.normalize("NFD", "Điều KIỆN tốt nghiệp")
    assert tokenize(decomposed) == ["điều", "kiện", "tốt", "nghiệp"]
    assert tokenize("") == []


@pytest.fixture
def dense(tmp_path: Path) -> DenseIndex:
    index = DenseIndex(tmp_path / "chroma", HashingEmbedder())
    index.upsert(ROWS)
    return index


def test_dense_filters_by_version_ids(dense: DenseIndex) -> None:
    hits = dense.search("tín chỉ tốt nghiệp", ["v_new"], top_k=5)
    assert [h.chunk_id for h in hits] == ["c2"]
    both = dense.search("tín chỉ tốt nghiệp", ["v_old", "v_new"], top_k=5)
    assert {h.chunk_id for h in both} == {"c1", "c2"}
    assert both[0].score >= both[1].score


def test_dense_empty_version_set_returns_nothing(dense: DenseIndex) -> None:
    assert dense.search("tín chỉ", [], top_k=5) == []
    assert dense.search("tín chỉ", ["v_missing"], top_k=5) == []


def test_dense_upsert_is_idempotent(dense: DenseIndex) -> None:
    dense.upsert(ROWS)
    assert dense.count() == len(ROWS)
    dense.upsert([Row("c2", "v_new", "Nội dung đã sửa về chuẩn đầu ra.")])
    assert dense.count() == len(ROWS)
    assert dense.chunk_ids("v_new") == {"c2"}


def test_dense_delete_versions(dense: DenseIndex) -> None:
    dense.delete_versions(["v_old", "v_fee"])
    dense.delete_versions(["v_old"])  # chạy lại vẫn an toàn
    dense.delete_versions([])
    assert dense.count(["v_old", "v_fee"]) == 0
    assert dense.count() == 2
    assert dense.search("tín chỉ", ["v_old"], top_k=5) == []


def test_dense_persists_and_rejects_other_embedder(tmp_path: Path) -> None:
    path = tmp_path / "chroma"
    DenseIndex(path, HashingEmbedder(64)).upsert(ROWS)
    assert DenseIndex(path, HashingEmbedder(64)).count() == len(ROWS)
    with pytest.raises(EmbeddingMismatchError):
        DenseIndex(path, HashingEmbedder(128))


def test_bm25_filters_by_version_and_finds_document_number() -> None:
    index = Bm25Index()
    index.publish(index.prepare(ROWS))
    hits = index.search("123/QĐ-HV", ["v_old", "v_new"], top_k=5)
    assert [h.chunk_id for h in hits] == ["c1"]
    assert [h.chunk_id for h in index.search("123/QĐ-HV", ["v_new"], top_k=5)] == []
    assert index.search("tín chỉ", [], top_k=5) == []
    assert index.search("", ["v_old"], top_k=5) == []


def test_bm25_empty_corpus_is_safe() -> None:
    index = Bm25Index()
    assert index.search("bất kỳ", ["v1"]) == []
    assert len(index.current()) == 0
    index.publish(index.prepare([]))
    assert index.search("bất kỳ", ["v1"]) == []


def test_bm25_ranking_prefers_matching_chunk() -> None:
    index = Bm25Index()
    index.rebuild(lambda: ROWS)
    hits = index.search("học phí kế toán", ["v_old", "v_new", "v_fee", "v_other"], top_k=3)
    assert hits[0].chunk_id == "c3"


def test_snapshot_swap_keeps_old_reader_consistent() -> None:
    index = Bm25Index()
    index.rebuild(lambda: ROWS[:2])
    old = index.current()
    new = index.derive(add=[ROWS[2]], remove_versions=["v_old"])
    assert index.current() is old  # chưa công bố thì người đọc chưa thấy
    previous = index.publish(new)
    assert previous is old
    assert index.current() is new
    assert new.generation == old.generation + 1
    # Người đọc giữ snapshot cũ vẫn thấy dữ liệu cũ.
    assert [h.chunk_id for h in old.search("123/QĐ-HV", ["v_old"])] == ["c1"]
    assert new.search("123/QĐ-HV", ["v_old"]) == []
    assert {h.chunk_id for h in new.search("tín chỉ", ["v_new", "v_fee"])} == {"c2", "c3"}
    assert new.version_ids == {"v_new", "v_fee"}


def test_derive_replaces_same_chunk_id() -> None:
    index = Bm25Index()
    index.rebuild(lambda: ROWS)
    updated = index.derive(add=[Row("c2", "v_new", "Nội dung hoàn toàn khác về ngoại ngữ.")])
    assert len(updated) == len(ROWS)
    assert updated.search("ngoại ngữ", ["v_new"])[0].chunk_id == "c2"
    assert updated.search("145", ["v_new"]) == []


def test_concurrent_readers_see_whole_snapshots() -> None:
    index = Bm25Index()
    a = [Row(f"a{i}", "v_a", f"alpha token {i}") for i in range(20)]
    b = [Row(f"b{i}", "v_b", f"beta token {i}") for i in range(20)]
    snap_a, snap_b = index.prepare(a), index.prepare(b)
    index.publish(snap_a)
    stop = threading.Event()
    errors: list[str] = []

    def reader() -> None:
        while not stop.is_set():
            snap = index.current()
            ids = {h.chunk_id[0] for h in snap.search("token", ["v_a", "v_b"], top_k=50)}
            if len(ids) != 1:
                errors.append(f"snapshot trộn: {ids}")

    threads = [threading.Thread(target=reader) for _ in range(4)]
    for thread in threads:
        thread.start()
    for i in range(50):
        index.publish(snap_b if i % 2 == 0 else snap_a)
    stop.set()
    for thread in threads:
        thread.join()
    assert errors == []
