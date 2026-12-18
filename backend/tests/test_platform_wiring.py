"""Ghép thật Phase 01: bcrypt, PyJWT, router tài khoản, xác thực và thống kê."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import jwt
import psycopg
import pytest
from fastapi.testclient import TestClient

from app.auth.crypto import JwtCodec
from app.core.modules import MODULES
from app.main import create_app
from tests.conftest import make_settings
from tests.w2_db import ACCOUNTS_DDL, run_worker_migrations, seed_account, worker_schema

ADMIN_PASSWORD = "MatKhauAdmin#01"
SECRET = "k" * 40


@pytest.fixture
def real_client(test_database_url: str, tmp_path: Path) -> Iterator[TestClient]:
    from app.accounts.passwords import BcryptPasswordHasher

    with (
        worker_schema(test_database_url) as (_schema, dsn),
        psycopg.connect(dsn, autocommit=True) as seed,
    ):
        seed.execute(ACCOUNTS_DDL)
        run_worker_migrations(dsn, tmp_path, with_documents=True)
        seed_account(
            seed,
            user_id="usr_admin",
            email="admin@example.com",
            role="admin",
            is_change_pass=True,
            cohort=None,
            password_hash=BcryptPasswordHasher(rounds=4).hash(ADMIN_PASSWORD),
        )
        settings = make_settings(tmp_path, database_url=dsn, auth_jwt_secret=SECRET)
        with TestClient(create_app(settings)) as client:
            yield client


def test_platform_modules_are_registered() -> None:
    assert {module.name for module in MODULES} >= {"accounts", "auth", "stats"}


def test_login_with_real_crypto_unlocks_admin_apis(real_client: TestClient) -> None:
    login = real_client.post(
        "/auth/login", json={"email": "admin@example.com", "password": ADMIN_PASSWORD}
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    stats = real_client.get("/admin/stats", headers=headers)
    assert stats.status_code == 200, stats.text
    assert real_client.get("/users", headers=headers).status_code == 200
    assert real_client.get("/admin/stats").status_code == 401


def test_wrong_password_and_forged_token_are_rejected(real_client: TestClient) -> None:
    bad = real_client.post(
        "/auth/login", json={"email": "admin@example.com", "password": "sai-mat-khau-1"}
    )
    assert bad.status_code == 401
    forged = jwt.encode(
        {"sub": "usr_admin", "sid": "x", "exp": datetime.now(UTC) + timedelta(hours=1)},
        "z" * 40,
        algorithm="HS256",
    )
    response = real_client.get("/admin/stats", headers={"Authorization": f"Bearer {forged}"})
    assert response.status_code == 401


def test_expired_token_raises_unauthenticated() -> None:
    codec = JwtCodec(SECRET)
    token = codec.issue_access_token(
        user_id="u",
        session_id="s",
        role="admin",
        is_change_pass=False,
        expires_at=datetime.now(UTC) - timedelta(seconds=5),
    )
    from app.core.errors import ApiError

    with pytest.raises(ApiError) as info:
        codec.verify(token)
    assert info.value.status_code == 401
