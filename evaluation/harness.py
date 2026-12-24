"""Dựng ứng dụng backend thật trên PostgreSQL riêng, nạp kho tài liệu, đăng nhập theo persona.

Mọi bước đi qua HTTP của `create_app` (đăng nhập, tạo nhóm, tải tài liệu, hỏi đáp); chỉ mô hình,
reranker và (ở chế độ mock) embedder được thay qua `configure_chat`/`configure_documents`.
Không sửa `backend/app`.
"""

from __future__ import annotations

import json
import logging
import mimetypes
import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

import psycopg
from app.accounts.passwords import BcryptPasswordHasher
from app.core.config import Settings, load_settings
from app.core.migrate import MIGRATIONS_DIR, run_migrations
from app.documents.backends import IndexingAdapter, ParsingAdapter
from app.indexing import Bm25Index, DenseIndex, HashingEmbedder
from app.main import create_app
from app.models import HttpModelClient, ModelClient
from app.retrieval import LexicalFakeReranker
from fastapi.testclient import TestClient
from pydantic import SecretStr

from evaluation.config import EVAL_OVERRIDES
from evaluation.dataset import Dataset, DatasetError, ManifestDoc, Persona
from evaluation.metering import MeteredModel, UsageLedger
from evaluation.mock import MockModel

logger = logging.getLogger(__name__)

EVAL_PASSWORD = "MatKhauDanhGia#01"
ADMIN_EMAIL = "eval-admin@example.com"
DEFAULT_GROUP = "Tài liệu đánh giá"
MOCK_TAU1 = 0.2  # LexicalFakeReranker không được hiệu chuẩn như cross-encoder thật
JWT_SECRET = "k" * 40
MIME = {".txt": "text/plain", ".pdf": "application/pdf"}
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MAX_JOB_STEPS = 10_000


def with_search_path(database_url: str, schema: str) -> str:
    """Gắn `options=-csearch_path=<schema>` vào DSN để pool dùng đúng schema riêng."""
    separator = "&" if "?" in database_url else "?"
    return f"{database_url}{separator}options={quote(f'-csearch_path={schema}')}"


def persona_key(persona: Persona) -> str:
    return f"{persona.role}:{persona.cohort or '-'}"


def persona_email(persona: Persona) -> str:
    return f"eval-{persona.role}-{(persona.cohort or 'none').lower()}@example.com"


@contextmanager
def isolated_schema(database_url: str, prefix: str) -> Iterator[str]:
    """Tạo schema tạm `<prefix><hex>`, áp migration, trả DSN có search_path, xóa schema khi xong."""
    schema = f"{prefix}{uuid4().hex[:12]}"
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute(f'CREATE SCHEMA "{schema}"')
    dsn = with_search_path(database_url, schema)
    try:
        run_migrations(dsn, MIGRATIONS_DIR)
        yield dsn
    finally:
        with psycopg.connect(database_url, autocommit=True) as connection:
            connection.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')


def seed_accounts(dsn: str, personas: list[Persona]) -> None:
    hashed = BcryptPasswordHasher(rounds=4).hash(EVAL_PASSWORD)
    rows = [("usr_eval_admin", ADMIN_EMAIL, "admin", None)]
    rows += [
        (f"usr_eval_{index:03d}", persona_email(p), p.role, p.cohort)
        for index, p in enumerate(personas, start=1)
    ]
    with psycopg.connect(dsn, autocommit=True) as connection:
        for user_id, email, role, cohort in rows:
            connection.execute(
                """
                INSERT INTO accounts
                    (user_id, email, full_name, role, cohort, status, is_change_pass, password_hash)
                VALUES (%s, %s, %s, %s, %s, 'active', true, %s)
                """,
                (user_id, email, "Tài khoản đánh giá", role, cohort, hashed),
            )


@dataclass(slots=True)
class EvalApp:
    """Ứng dụng đang chạy cùng tiêu đề xác thực theo persona."""

    client: TestClient
    settings: Settings
    ledger: UsageLedger
    tokens: dict[str, dict[str, str]] = field(default_factory=dict)
    ingested: list[str] = field(default_factory=list)

    def headers(self, persona: Persona) -> dict[str, str]:
        key = persona_key(persona)
        if key not in self.tokens:
            self.tokens[key] = self._login(persona_email(persona))
        return self.tokens[key]

    def _login(self, email: str) -> dict[str, str]:
        response = self.client.post("/auth/login", json={"email": email, "password": EVAL_PASSWORD})
        if response.status_code != 200:
            raise DatasetError(
                f"Đăng nhập tài khoản đánh giá thất bại (HTTP {response.status_code})"
            )
        return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _mime(path: Path) -> str:
    if path.suffix.lower() == ".docx":
        return DOCX_MIME
    return (
        MIME.get(path.suffix.lower())
        or mimetypes.guess_type(path.name)[0]
        or "application/octet-stream"
    )


def _build_settings(base: Settings | None, dsn: str, workdir: Path, *, mock: bool) -> Settings:
    paths = {
        "database_url": dsn,
        "chroma_path": workdir / "chroma",
        "temp_dir": workdir / "tmp",
        "uploads_dir": workdir / "uploads",
        # `model_copy` không validate, nên phải truyền đúng kiểu SecretStr.
        "auth_jwt_secret": SecretStr(JWT_SECRET),
        **EVAL_OVERRIDES,
    }
    if base is not None:
        return base.model_copy(update=paths)
    extra = {"retrieval_tau1": MOCK_TAU1} if mock else {}
    return load_settings(_env_file=None, **paths, **extra)


def _install_runtime(*, mock: bool, workdir: Path, ledger: UsageLedger, settings: Settings) -> None:
    # Nhập muộn: `app.chat.module` chỉ nhập được sau khi `app.main` đã nạp (vòng nhập của backend).
    from app.chat import module as chat_module
    from app.documents import module as documents_module

    inner: ModelClient = MockModel() if mock else HttpModelClient(settings)
    model = MeteredModel(inner, ledger)
    if mock:
        dense = DenseIndex(workdir / "chroma", HashingEmbedder())
        indexer = IndexingAdapter(dense, Bm25Index())
        documents_module.configure_documents(parser=ParsingAdapter(), indexer=indexer)
        chat_module.configure_chat(model=model, reranker=LexicalFakeReranker())
    else:
        documents_module.configure_documents(parser=None, indexer=None)
        chat_module.configure_chat(model=model, reranker=None)


def _reset_runtime() -> None:
    from app.chat import module as chat_module
    from app.documents import module as documents_module

    documents_module.configure_documents(parser=None, indexer=None)
    chat_module.configure_chat(model=None, reranker=None)


def _ingest(app: EvalApp, dataset: Dataset, admin: dict[str, str]) -> None:
    client = app.client
    groups: dict[str, str] = {}
    for doc in dataset.manifest:
        name = doc.group or DEFAULT_GROUP
        if name in groups:
            continue
        response = client.post(
            "/document-groups",
            json={"name": name, "context_enabled": doc.context_enabled},
            headers=admin,
        )
        if response.status_code != 201:
            raise DatasetError(f"Tạo nhóm tài liệu thất bại (HTTP {response.status_code})")
        groups[name] = str(response.json()["group_id"])

    jobs: list[tuple[ManifestDoc, str]] = []
    for doc in dataset.manifest:
        path = dataset.resolve_file(doc)
        data = {
            "doc_id": doc.doc_id,
            "version": doc.version,
            "title": doc.title or doc.doc_id,
            "issuer": doc.issuer or "Học viện mẫu",
            "group_id": groups[doc.group or DEFAULT_GROUP],
            "access_role": doc.access_role,
            "context_enabled": "true" if doc.context_enabled else "false",
            "cohorts": json.dumps(list(doc.cohorts)),
            "effective_date": doc.effective_date,
            "source_note": "Kho đánh giá (dữ liệu giả lập)",
        }
        if doc.expires_on:
            data["expires_on"] = doc.expires_on
        response = client.post(
            "/documents",
            data=data,
            files={"file": (path.name, path.read_bytes(), _mime(path))},
            headers=admin,
        )
        if response.status_code not in (200, 202):
            code = response.json().get("code") if response.content else None
            raise DatasetError(
                f"Tải {doc.doc_id}@{doc.version} thất bại (HTTP {response.status_code}, {code})"
            )
        jobs.append((doc, str(response.json().get("job_id") or "")))

    worker = client.app.state.ingestion_worker  # type: ignore[attr-defined]
    worker.stop()  # luồng nền dừng; harness tự rút hàng chờ để biết khi nào xong
    steps = 0
    while worker.run_once():
        steps += 1
        if steps > MAX_JOB_STEPS:
            raise DatasetError("Hàng chờ nạp không cạn")

    for doc, job_id in jobs:
        if not job_id:
            continue
        status = client.get(f"/documents/jobs/{job_id}", headers=admin).json()
        if status.get("status") != "ready":
            raise DatasetError(
                f"Nạp {doc.doc_id}@{doc.version} không thành công ({status.get('status')})"
            )
        app.ingested.append(f"{doc.doc_id}@{doc.version}")


@contextmanager
def running_app(
    dataset: Dataset,
    personas: list[Persona],
    *,
    database_url: str,
    schema_prefix: str,
    mock: bool,
    base_settings: Settings | None = None,
) -> Iterator[EvalApp]:
    """Dựng schema, tài khoản, ứng dụng, kho tài liệu; dọn sạch khi thoát."""
    workdir = Path(tempfile.mkdtemp(prefix="eval-run-"))
    ledger = UsageLedger()
    try:
        with isolated_schema(database_url, schema_prefix) as dsn:
            seed_accounts(dsn, personas)
            settings = _build_settings(base_settings, dsn, workdir, mock=mock)
            _install_runtime(mock=mock, workdir=workdir, ledger=ledger, settings=settings)
            try:
                with TestClient(create_app(settings)) as client:
                    app = EvalApp(client=client, settings=settings, ledger=ledger)
                    admin = app._login(ADMIN_EMAIL)
                    _ingest(app, dataset, admin)
                    ledger.reset()
                    yield app
            finally:
                _reset_runtime()
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
