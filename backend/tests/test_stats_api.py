"""Kiểm tra GET /admin/stats, bộ đếm và quyền Admin."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.auth.dependencies import TokenClaims
from app.auth.sessions import create_session
from app.core.timestamps import format_iso_utc
from app.main import create_app
from app.stats.collectors import CollectorRegistry
from app.stats.repository import increment_metric, read_daily
from app.stats.router import router as stats_router
from app.stats.service import StatsService
from app.stats.vietnam_day import daily_window, vietnam_today
from tests.conftest import make_settings
from tests.w2_db import ACCOUNTS_DDL, run_worker_migrations, seed_account, worker_schema


class FakeVerifier:
    def verify(self, token: str) -> TokenClaims:
        kind, session_id, user_id = token.split(":")
        assert kind == "jwt"
        return TokenClaims(
            user_id=user_id,
            session_id=session_id,
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        )


@pytest.fixture
def stats_ctx(
    test_database_url: str, tmp_path: Path
) -> Iterator[tuple[TestClient, str, list[str]]]:
    with (
        worker_schema(test_database_url) as (_schema, dsn),
        psycopg.connect(dsn, autocommit=True) as seed,
    ):
        seed.execute(ACCOUNTS_DDL)
        run_worker_migrations(dsn, tmp_path, with_documents=True)
        seed_account(seed, user_id="usr_admin", email="quantri.mau@example.com", role="admin")
        seed_account(seed, user_id="usr_student", email="sinhvien.mau@example.com")
        seed_account(
            seed,
            user_id="usr_temp",
            email="tam.mau@example.com",
            is_change_pass=False,
        )
        tokens: list[str] = []
        for user_id in ("usr_admin", "usr_student"):
            created = create_session(seed, user_id=user_id)
            tokens.append(f"jwt:{created.session_id}:{user_id}")
        created = create_session(seed, user_id="usr_temp")
        tokens.append(f"jwt:{created.session_id}:usr_temp")
        app = create_app(make_settings(tmp_path, database_url=dsn))
        app.include_router(stats_router)
        with TestClient(app) as client:
            app.state.auth_token_verifier = FakeVerifier()
            app.state.stats_service = StatsService(collectors=CollectorRegistry(), days=7)
            yield client, dsn, tokens


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_admin_stats_shape_and_zero_fill(
    stats_ctx: tuple[TestClient, str, list[str]],
) -> None:
    client, dsn, tokens = stats_ctx
    today = vietnam_today()
    with psycopg.connect(dsn, autocommit=True) as conn:
        increment_metric(conn, stat_date=today, metric="questions", amount=4)
        increment_metric(conn, stat_date=today, metric="ingestions", amount=1)
    response = client.get("/admin/stats", headers=_auth(tokens[0]))
    assert response.status_code == 200
    body = response.json()
    assert body["timezone"] == "Asia/Ho_Chi_Minh"
    assert body["daily"]["from"] == (today - timedelta(days=6)).isoformat()
    assert body["daily"]["to"] == today.isoformat()
    assert len(body["daily"]["items"]) == 7
    assert [item["stat_date"] for item in body["daily"]["items"]] == [
        day.isoformat() for day in daily_window(today)
    ]
    assert body["daily"]["items"][-1]["questions"] == 4
    assert body["daily"]["items"][-1]["ingestions"] == 1
    assert body["daily"]["items"][0]["questions"] == 0
    assert body["daily"]["totals"] == {
        "questions": 4,
        "ingestions": 1,
        "ingestion_errors": 0,
    }
    assert body["collectors"]["questions"] == {"module": "chat", "status": "not_registered"}
    assert body["accounts"]["total"] == 3
    assert body["accounts"]["by_role"]["admin"] == 1
    assert body["documents"]["total"] == 0
    assert body["documents"]["by_format"] == {"pdf": 0, "docx": 0, "txt": 0}


def test_stats_rejects_student_and_temp_password(
    stats_ctx: tuple[TestClient, str, list[str]],
) -> None:
    client, _dsn, tokens = stats_ctx
    student = client.get("/admin/stats", headers=_auth(tokens[1]))
    assert student.status_code == 403
    assert student.json()["code"] == "forbidden"
    temp = client.get("/admin/stats", headers=_auth(tokens[2]))
    assert temp.status_code == 403
    assert temp.json()["code"] == "password_change_required"
    missing = client.get("/admin/stats")
    assert missing.status_code == 401
    assert missing.json()["code"] == "unauthenticated"


def test_stats_rejects_date_query(
    stats_ctx: tuple[TestClient, str, list[str]],
) -> None:
    client, _dsn, tokens = stats_ctx
    response = client.get("/admin/stats?from=2026-01-01", headers=_auth(tokens[0]))
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_input"


def test_increment_is_atomic(
    stats_ctx: tuple[TestClient, str, list[str]],
) -> None:
    _client, dsn, _tokens = stats_ctx
    today = vietnam_today()
    with (
        psycopg.connect(dsn, autocommit=True) as first,
        psycopg.connect(dsn, autocommit=True) as second,
    ):
        increment_metric(first, stat_date=today, metric="questions", amount=2)
        increment_metric(second, stat_date=today, metric="questions", amount=3)
        stored = read_daily(first, today, today)
    assert stored[today]["questions"] == 5


def test_registered_collector_status(
    stats_ctx: tuple[TestClient, str, list[str]],
) -> None:
    client, _dsn, tokens = stats_ctx
    registry = CollectorRegistry()
    registry.register("questions")
    client.app.state.stats_service = StatsService(collectors=registry)
    body = client.get("/admin/stats", headers=_auth(tokens[0])).json()
    assert body["collectors"]["questions"]["status"] == "registered"
    assert body["collectors"]["ingestions"]["status"] == "not_registered"


def test_vietnam_day_boundary() -> None:
    utc_late = datetime(2026, 12, 7, 17, 30, tzinfo=UTC)
    assert vietnam_today(utc_late) == date(2026, 12, 8)
    assert utc_late.astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).date() == date(2026, 12, 8)
    assert format_iso_utc(datetime(2026, 12, 7, 9, 0, tzinfo=UTC)) == "2026-12-07T09:00:00Z"
