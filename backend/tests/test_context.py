"""Kiểm tra RequestContext và ngân sách thời gian."""

from __future__ import annotations

import time
from typing import Annotated, cast

from fastapi import Depends
from fastapi.testclient import TestClient
from psycopg import Connection

from app.core.context import RequestContext, request_context
from app.main import create_app
from tests.conftest import make_settings


def test_remaining_decreases() -> None:
    ctx = RequestContext(
        request_id="r1",
        connection=cast(Connection, object()),
        principal=None,
        deadline=time.monotonic() + 0.05,
    )
    first = ctx.remaining()
    time.sleep(0.06)
    assert first > 0
    assert ctx.remaining() == 0.0


def test_request_context_dependency(tmp_path, test_database_url: str) -> None:
    app = create_app(make_settings(tmp_path, database_url=test_database_url))

    @app.get("/ngu-canh")
    async def ngu_canh(
        ctx: Annotated[RequestContext, Depends(request_context(budget_seconds=5.0))],
    ) -> dict[str, object]:
        row = ctx.connection.execute("SELECT 1").fetchone()
        return {
            "request_id": ctx.request_id,
            "db_value": row[0] if row else None,
            "principal": ctx.principal,
            "has_budget": 0 < ctx.remaining() <= 5.0,
        }

    with TestClient(app) as client:
        response = client.get("/ngu-canh")
    assert response.status_code == 200
    body = response.json()
    assert body["db_value"] == 1
    assert body["principal"] is None
    assert body["has_budget"] is True
    assert body["request_id"] == response.headers["X-Request-ID"]
