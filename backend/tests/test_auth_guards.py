"""Kiểm tra dependency chặn API theo phiên, role và cờ đổi mật khẩu tạm."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated

import psycopg
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.auth.dependencies import TokenClaims, require_active_principal, require_admin
from app.auth.principal import AuthPrincipal
from app.auth.sessions import create_session
from app.main import create_app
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


def _build_app(settings) -> FastAPI:
    app = create_app(settings)

    @app.get("/bao-ve")
    def protected(
        principal: Annotated[AuthPrincipal, Depends(require_active_principal)],
    ) -> dict[str, str]:
        return {"user_id": principal.user_id}

    @app.get("/quan-tri")
    def admin_only(
        principal: Annotated[AuthPrincipal, Depends(require_admin)],
    ) -> dict[str, str]:
        return {"role": principal.role}

    return app


@pytest.fixture
def guard_ctx(
    test_database_url: str, tmp_path: Path
) -> Iterator[tuple[TestClient, dict[str, str]]]:
    with (
        worker_schema(test_database_url) as (_schema, dsn),
        psycopg.connect(dsn, autocommit=True) as seed,
    ):
        seed.execute(ACCOUNTS_DDL)
        run_worker_migrations(dsn, tmp_path)
        seed_account(seed, user_id="usr_admin", email="quantri@example.com", role="admin")
        seed_account(seed, user_id="usr_student", email="sinhvien@example.com")
        seed_account(
            seed,
            user_id="usr_temp",
            email="tam@example.com",
            is_change_pass=False,
        )
        tokens = {}
        for name, user_id in (
            ("admin", "usr_admin"),
            ("student", "usr_student"),
            ("temp", "usr_temp"),
        ):
            created = create_session(seed, user_id=user_id)
            tokens[name] = f"jwt:{created.session_id}:{user_id}"
        app = _build_app(make_settings(tmp_path, database_url=dsn))
        with TestClient(app) as client:
            app.state.auth_token_verifier = FakeVerifier()
            yield client, tokens


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_missing_token_is_401(guard_ctx: tuple[TestClient, dict[str, str]]) -> None:
    client, _tokens = guard_ctx
    response = client.get("/bao-ve")
    assert response.status_code == 401
    assert response.json()["code"] == "unauthenticated"


def test_active_account_passes(guard_ctx: tuple[TestClient, dict[str, str]]) -> None:
    client, tokens = guard_ctx
    response = client.get("/bao-ve", headers=_auth(tokens["student"]))
    assert response.status_code == 200
    assert response.json() == {"user_id": "usr_student"}


def test_temp_password_blocks_protected_api(
    guard_ctx: tuple[TestClient, dict[str, str]],
) -> None:
    client, tokens = guard_ctx
    response = client.get("/bao-ve", headers=_auth(tokens["temp"]))
    assert response.status_code == 403
    assert response.json()["code"] == "password_change_required"
    assert (
        response.json()["message"]
        == "Tài khoản phải đổi mật khẩu tạm trước khi dùng chức năng này."
    )


def test_admin_route_rejects_student(guard_ctx: tuple[TestClient, dict[str, str]]) -> None:
    client, tokens = guard_ctx
    response = client.get("/quan-tri", headers=_auth(tokens["student"]))
    assert response.status_code == 403
    assert response.json()["code"] == "forbidden"
    allowed = client.get("/quan-tri", headers=_auth(tokens["admin"]))
    assert allowed.status_code == 200
    assert allowed.json() == {"role": "admin"}


def test_admin_route_requires_password_change_first(
    guard_ctx: tuple[TestClient, dict[str, str]],
) -> None:
    client, tokens = guard_ctx
    with psycopg.connect(client.app.state.settings.database_url, autocommit=True) as conn:
        conn.execute("UPDATE accounts SET is_change_pass = false WHERE user_id = 'usr_admin'")
    response = client.get("/quan-tri", headers=_auth(tokens["admin"]))
    assert response.status_code == 403
    assert response.json()["code"] == "password_change_required"
