"""Dữ liệu mẫu trong PostgreSQL thật và chỉ mục giả lập cho test truy xuất."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest

from app.core.migrate import MIGRATIONS_DIR, run_migrations
from app.documents.catalog.public import read_chunks
from app.indexing import Bm25Index, DenseIndex, HashingEmbedder
from app.retrieval import LexicalFakeReranker, Retriever
from tests.w2_db import with_search_path

LONG_AGO = date(2020, 1, 1)


@pytest.fixture
def conn(test_database_url: str) -> Iterator[psycopg.Connection[tuple[object, ...]]]:
    schema = f"ret_{uuid4().hex[:12]}"
    with psycopg.connect(test_database_url, autocommit=True) as admin:
        admin.execute(f'CREATE SCHEMA "{schema}"')
    dsn = with_search_path(test_database_url, schema)
    run_migrations(dsn, MIGRATIONS_DIR)
    connection = psycopg.connect(dsn, autocommit=True)
    try:
        yield connection
    finally:
        connection.close()
        with psycopg.connect(test_database_url, autocommit=True) as admin:
            admin.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')


@dataclass
class Corpus:
    connection: psycopg.Connection[tuple[object, ...]]
    chroma_dir: Path
    groups: dict[str, str] = field(default_factory=dict)
    counter: int = 0

    def _next(self) -> int:
        self.counter += 1
        return self.counter

    def group(self, name: str, *, context: bool = True) -> str:
        if name not in self.groups:
            group_id = f"grp_{name}"
            self.connection.execute(
                "INSERT INTO document_groups (group_id, name, context_enabled) VALUES (%s,%s,%s)",
                (group_id, name, context),
            )
            self.groups[name] = group_id
        return self.groups[name]

    def document(
        self,
        doc_id: str,
        *,
        group: str = "chung",
        group_context: bool = True,
        access_role: str = "student",
        context: bool = True,
    ) -> None:
        group_id = self.group(group, context=group_context)
        self.connection.execute(
            """INSERT INTO documents (doc_id, group_id, access_role, context_enabled, format)
               VALUES (%s,%s,%s,%s,'txt')""",
            (doc_id, group_id, access_role, context),
        )

    def version(
        self,
        doc_id: str,
        version: str,
        texts: list[str],
        *,
        title: str | None = None,
        cohorts: tuple[str, ...] = (),
        effective: date = LONG_AGO,
        expires: date | None = None,
        status: str = "published",
        file_path: str | None = "mau.pdf",
    ) -> str:
        version_id = f"ver_{doc_id}_{version}"
        self.connection.execute(
            """INSERT INTO document_versions
               (version_id, doc_id, version, title, cohorts, effective_date, expires_on,
                publish_status, file_hash, file_path)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'sha256:abc',%s)""",
            (
                version_id,
                doc_id,
                version,
                title or f"Tài liệu {doc_id}",
                list(cohorts),
                effective,
                expires,
                status,
                file_path,
            ),
        )
        for index, text in enumerate(texts):
            self.connection.execute(
                """INSERT INTO document_chunks
                   (chunk_id, version_id, chunk_index, text, page, section, paragraph)
                   VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                (
                    f"chk_{doc_id}_{version}_{index}",
                    version_id,
                    index,
                    text,
                    index + 1,
                    "Điều 1",
                    2,
                ),
            )
        return version_id

    def index_all(self) -> tuple[DenseIndex, Bm25Index]:
        """Chỉ mục hóa mọi chunk hiện có, kể cả bản chưa công bố, để thử lọc ở truy xuất."""
        versions = [
            row[0] for row in self.connection.execute("SELECT version_id FROM document_versions")
        ]
        chunks = read_chunks(self.connection, versions)
        dense = DenseIndex(self.chroma_dir, HashingEmbedder())
        dense.upsert(chunks)
        bm25 = Bm25Index()
        bm25.publish(bm25.prepare(chunks))
        return dense, bm25


@pytest.fixture
def corpus(conn: psycopg.Connection[tuple[object, ...]], tmp_path: Path) -> Corpus:
    return Corpus(conn, tmp_path / "chroma")


def make_retriever(
    corpus: Corpus, *, tau1: float = 0.2, pool: int = 15, supplemental_pool: int = 30
) -> Retriever:
    dense, bm25 = corpus.index_all()
    return Retriever(
        dense,
        bm25,
        LexicalFakeReranker(),
        tau1=tau1,
        pool_size=pool,
        supplemental_pool_size=supplemental_pool,
    )


def tomorrow() -> date:
    return date.today() + timedelta(days=2)
