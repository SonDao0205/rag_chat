"""Adapter parser và chỉ mục thật (HashingEmbedder, không tải model)."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import psycopg
import pytest

from app.core.config import BACKEND_DIR
from app.documents.backends import IndexingAdapter, ParsingAdapter
from app.documents.catalog.file_lookup import PostgresUploadedFileCatalog
from app.documents.ingestion.ports import IndexableChunk
from app.documents.ingestion.ports import ParseError as IngestionParseError
from app.indexing import Bm25Index, DenseIndex, HashingEmbedder

NEGATIVE = BACKEND_DIR.parent / "fixtures" / "documents" / "negative"


def test_parser_returns_chunks_with_location(tmp_path: Path) -> None:
    path = tmp_path / "quy-che.txt"
    path.write_text("Điều 1. Sinh viên đóng học phí đúng hạn.\n\nĐiều 2. Nghỉ học cần xin phép.")
    chunks = ParsingAdapter().parse(path, "txt")
    assert chunks
    assert all(chunk.text and chunk.token_count > 0 for chunk in chunks)


def test_parser_rejects_personal_list_fixture() -> None:
    with pytest.raises(IngestionParseError) as raised:
        ParsingAdapter().parse(NEGATIVE / "danh-sach-ca-nhan-gia-lap.txt", "txt")
    assert raised.value.code == "personal_data_detected"


def test_parser_maps_parser_error_to_ingestion_error(tmp_path: Path) -> None:
    path = tmp_path / "hong.pdf"
    path.write_bytes(b"khong phai pdf")
    with pytest.raises(IngestionParseError):
        ParsingAdapter().parse(path, "pdf")


def _indexer(tmp_path: Path) -> IndexingAdapter:
    return IndexingAdapter(
        DenseIndex(tmp_path / "chroma", HashingEmbedder(dimension=64)), Bm25Index()
    )


def test_indexer_publishes_and_removes_from_dense_and_bm25(tmp_path: Path) -> None:
    indexer = _indexer(tmp_path)
    indexer.index_version("ver_a", [IndexableChunk("chk_a0", 0, "hoc phi hoc ky")])
    indexer.index_version("ver_b", [IndexableChunk("chk_b0", 0, "ky tuc xa")])
    assert indexer.dense.chunk_ids("ver_a") == {"chk_a0"}
    assert [hit.chunk_id for hit in indexer.bm25.search("hoc phi", ["ver_a", "ver_b"])] == [
        "chk_a0"
    ]

    indexer.remove_versions(["ver_a"])
    assert indexer.dense.chunk_ids("ver_a") == set()
    assert indexer.bm25.search("hoc phi", ["ver_a", "ver_b"]) == []
    assert indexer.dense.chunk_ids("ver_b") == {"chk_b0"}


def test_reindexing_same_version_does_not_duplicate(tmp_path: Path) -> None:
    indexer = _indexer(tmp_path)
    for _ in range(2):
        indexer.index_version("ver_a", [IndexableChunk("chk_a0", 0, "hoc phi")])
    assert len(indexer.bm25.search("hoc phi", ["ver_a"])) == 1
    assert indexer.dense.count(["ver_a"]) == 1


def test_discard_version_clears_unpublished_traces(tmp_path: Path) -> None:
    indexer = _indexer(tmp_path)
    indexer.index_version("ver_a", [IndexableChunk("chk_a0", 0, "hoc phi")])
    indexer.discard_version("ver_a")
    assert indexer.dense.count() == 0
    assert indexer.bm25.search("hoc phi", ["ver_a"]) == []


def test_catalog_lookup_reads_published_version(schema_dsn: str) -> None:
    with psycopg.connect(schema_dsn, autocommit=True) as connection:
        connection.execute("INSERT INTO document_groups (group_id, name) VALUES ('grp_1', 'Nhóm')")
        connection.execute(
            "INSERT INTO documents (doc_id, group_id, access_role, format)"
            " VALUES ('doc_1', 'grp_1', 'lecturer', 'txt')"
        )
        today = date.today()
        connection.execute(
            "INSERT INTO document_versions (version_id, doc_id, version, title, effective_date,"
            " expires_on, publish_status, file_hash, file_path)"
            " VALUES ('ver_1', 'doc_1', 'v1', 'Quy chế', %s, %s, 'published',"
            " 'sha256:abc', 'ver_1.txt')",
            (today - timedelta(days=2), today + timedelta(days=9)),
        )
    from psycopg_pool import ConnectionPool

    with ConnectionPool(schema_dsn, min_size=1, max_size=1, open=True) as pool:
        catalog = PostgresUploadedFileCatalog(pool)
        record = catalog.find_by_path("ver_1.txt")
        assert record is not None
        assert record.approved is True
        assert record.access_role == "lecturer"
        assert catalog.find_by_path("khong-co.txt") is None
