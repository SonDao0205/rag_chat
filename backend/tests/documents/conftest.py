"""Schema và ứng dụng thật (đăng nhập admin) cho test tài liệu."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.accounts.passwords import BcryptPasswordHasher
from app.core import modules
from app.core.migrate import MIGRATIONS_DIR, run_migrations
from app.documents import module as documents_module
from app.documents.ingestion.worker import IngestionWorker
from app.main import create_app
from tests.conftest import make_settings
from tests.documents.fakes import FakeIndexer, FakeParser
from tests.w2_db import seed_account, with_search_path

PASSWORD = "MatKhauMau#01"


@dataclass
class DocsApp:
    client: TestClient
    dsn: str
    settings_uploads: Path
    settings_temp: Path
    indexer: FakeIndexer
    worker: IngestionWorker
    headers: dict[str, str]

    def connect(self) -> psycopg.Connection[tuple[object, ...]]:
        return psycopg.connect(self.dsn, autocommit=True)


@pytest.fixture
def schema_dsn(test_database_url: str) -> Iterator[str]:
    schema = f"docs_{uuid4().hex[:12]}"
    with psycopg.connect(test_database_url, autocommit=True) as connection:
        connection.execute(f'CREATE SCHEMA "{schema}"')
    dsn = with_search_path(test_database_url, schema)
    run_migrations(dsn, MIGRATIONS_DIR)
    try:
        yield dsn
    finally:
        with psycopg.connect(test_database_url, autocommit=True) as connection:
            connection.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')


@pytest.fixture
def docs_app(schema_dsn: str, tmp_path: Path) -> Iterator[DocsApp]:
    with psycopg.connect(schema_dsn, autocommit=True) as seed:
        seed_account(
            seed,
            user_id="usr_admin",
            email="quantri.mau@example.com",
            role="admin",
            password_hash=BcryptPasswordHasher(rounds=4).hash(PASSWORD),
        )
    indexer = FakeIndexer()
    previous = (documents_module.RUNTIME.parser, documents_module.RUNTIME.indexer)
    documents_module.configure_documents(parser=FakeParser(), indexer=indexer)
    modules.MODULES.append(documents_module.DOCUMENTS_MODULE)
    settings = make_settings(tmp_path, database_url=schema_dsn, auth_jwt_secret="k" * 40)
    try:
        with TestClient(create_app(settings)) as client:
            worker: IngestionWorker = client.app.state.ingestion_worker  # type: ignore[attr-defined]
            worker.stop()  # test tự chạy run_once để xác định thứ tự
            login = client.post(
                "/auth/login", json={"email": "quantri.mau@example.com", "password": PASSWORD}
            )
            assert login.status_code == 200, login.text
            headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
            yield DocsApp(
                client=client,
                dsn=schema_dsn,
                settings_uploads=settings.uploads_dir,
                settings_temp=settings.temp_dir,
                indexer=indexer,
                worker=worker,
                headers=headers,
            )
    finally:
        modules.MODULES.remove(documents_module.DOCUMENTS_MODULE)
        documents_module.configure_documents(parser=previous[0], indexer=previous[1])
