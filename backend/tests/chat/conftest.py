"""Ứng dụng thật trên schema riêng, các bước hỏi đáp thay bằng bản giả."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.accounts.passwords import BcryptPasswordHasher
from app.chat.api import router
from app.chat.db import DbRunner
from app.chat.orchestrator import ChatOrchestrator
from app.chat.stats import register_question_collector
from app.chat.throttle import ChatRateLimiter
from app.core.migrate import MIGRATIONS_DIR, run_migrations
from app.main import create_app
from tests.chat.fakes import (
    FakeClarificationStore,
    FakeGenerator,
    FakePii,
    FakePlanner,
    FakeRetriever,
    FakeSourceAccess,
    FakeValidator,
)
from tests.conftest import make_settings
from tests.w2_db import seed_account, with_search_path

PASSWORD = "MatKhauMau#01"
USERS = {
    "student": ("usr_student", "sinhvien.mau@example.com", "student", "K2022"),
    "other": ("usr_other", "sinhvien.hai@example.com", "student", "K2023"),
    "lecturer": ("usr_lecturer", "giangvien.mau@example.com", "lecturer", None),
    "admin": ("usr_admin", "quantri.mau@example.com", "admin", None),
}


@dataclass
class ChatApp:
    client: TestClient
    dsn: str
    service: ChatOrchestrator
    planner: FakePlanner
    retriever: FakeRetriever
    generator: FakeGenerator
    validator: FakeValidator
    clarifications: FakeClarificationStore
    sources: FakeSourceAccess
    headers: dict[str, dict[str, str]]

    def connect(self) -> psycopg.Connection[tuple[object, ...]]:
        return psycopg.connect(self.dsn, autocommit=True)

    def ask(
        self, question: str, *, who: str = "student", session_id: str | None = None
    ) -> tuple[int, dict[str, object]]:
        body: dict[str, object] = {"question": question, "session_id": session_id}
        response = self.client.post("/chat", json=body, headers=self.headers[who])
        return response.status_code, response.json()

    def model_calls(self) -> int:
        return (
            len(self.planner.calls)
            + len(self.retriever.calls)
            + len(self.generator.calls)
            + self.validator.calls
        )


@pytest.fixture
def schema_dsn(test_database_url: str) -> Iterator[str]:
    schema = f"chat_{uuid4().hex[:12]}"
    with psycopg.connect(test_database_url, autocommit=True) as connection:
        connection.execute(f'CREATE SCHEMA "{schema}"')
    dsn = with_search_path(test_database_url, schema)
    run_migrations(dsn, MIGRATIONS_DIR)
    try:
        yield dsn
    finally:
        with psycopg.connect(test_database_url, autocommit=True) as connection:
            connection.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')


def build_chat_app(schema_dsn: str, tmp_path: Path, **overrides: object) -> Iterator[ChatApp]:
    with psycopg.connect(schema_dsn, autocommit=True) as seed:
        hashed = BcryptPasswordHasher(rounds=4).hash(PASSWORD)
        for user_id, email, role, cohort in USERS.values():
            seed_account(
                seed,
                user_id=user_id,
                email=email,
                role=role,
                cohort=cohort,
                is_change_pass=True,
                password_hash=hashed,
            )
    options: dict[str, object] = {
        "database_url": schema_dsn,
        "auth_jwt_secret": "k" * 40,
        "chat_rate_limit_per_minute": 1000,
        "chat_daily_quota": 1000,
        "chat_deadline_seconds": 5.0,
    }
    options.update(overrides)
    settings = make_settings(tmp_path, **options)
    with TestClient(create_app(settings)) as client:
        app = client.app
        planner, retriever = FakePlanner(), FakeRetriever()
        generator, validator = FakeGenerator(), FakeValidator()
        clarifications, sources = FakeClarificationStore(), FakeSourceAccess()
        service = ChatOrchestrator(
            planner=planner,
            retriever=retriever,
            generator=generator,
            validator=validator,
            clarifications=clarifications,
            pii=FakePii(),
            source_access=sources,
            db=DbRunner(app.state.db_pool, app.state.thread_pool),  # type: ignore[attr-defined]
            rate_limiter=ChatRateLimiter(per_minute=settings.chat_rate_limit_per_minute),
            deadline_seconds=settings.chat_deadline_seconds,
            daily_quota=settings.chat_daily_quota,
            retention_days=settings.chat_history_retention_days,
        )
        app.state.chat_service = service  # type: ignore[attr-defined]
        app.include_router(router)
        register_question_collector(app.state.stats_service.collectors)  # type: ignore[attr-defined]
        headers: dict[str, dict[str, str]] = {}
        for name, (_, email, _, _) in USERS.items():
            login = client.post("/auth/login", json={"email": email, "password": PASSWORD})
            assert login.status_code == 200, login.text
            headers[name] = {"Authorization": f"Bearer {login.json()['access_token']}"}
        yield ChatApp(
            client=client,
            dsn=schema_dsn,
            service=service,
            planner=planner,
            retriever=retriever,
            generator=generator,
            validator=validator,
            clarifications=clarifications,
            sources=sources,
            headers=headers,
        )


@pytest.fixture
def chat_app(schema_dsn: str, tmp_path: Path) -> Iterator[ChatApp]:
    yield from build_chat_app(schema_dsn, tmp_path)
