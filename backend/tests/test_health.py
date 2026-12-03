"""Kiểm tra /health, request_id và định dạng lỗi chung."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.errors import ApiError
from app.main import create_app
from tests.conftest import make_settings


def test_health_ok(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.headers["X-Request-ID"]


def test_request_id_unique(client: TestClient) -> None:
    first = client.get("/health").headers["X-Request-ID"]
    second = client.get("/health").headers["X-Request-ID"]
    assert first != second


def test_not_found_error_shape(client: TestClient) -> None:
    response = client.get("/khong-ton-tai")
    assert response.status_code == 404
    body = response.json()
    assert set(body) == {"code", "message", "request_id"}
    assert body["code"] == "not_found"
    assert body["request_id"] == response.headers["X-Request-ID"]


def test_api_error_shape(tmp_path: Path) -> None:
    app = create_app(make_settings(tmp_path))

    @app.get("/loi-nghiep-vu")
    async def loi_nghiep_vu() -> None:
        raise ApiError(409, "conflict", "Xung đột trạng thái.", headers={"X-Test": "1"})

    with TestClient(app) as client:
        response = client.get("/loi-nghiep-vu")
    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "conflict"
    assert body["message"] == "Xung đột trạng thái."
    assert body["request_id"] == response.headers["X-Request-ID"]
    assert response.headers["X-Test"] == "1"


def test_unexpected_error_hidden(tmp_path: Path) -> None:
    app = create_app(make_settings(tmp_path))

    @app.get("/loi-noi-bo")
    async def loi_noi_bo() -> None:
        raise RuntimeError("chi tiết nội bộ không được lộ")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/loi-noi-bo")
    assert response.status_code == 500
    body = response.json()
    assert body["code"] == "internal_error"
    assert "chi tiết nội bộ" not in body["message"]
    assert body["request_id"] == response.headers["X-Request-ID"]


def test_validation_error_shape(tmp_path: Path) -> None:
    app = create_app(make_settings(tmp_path))

    @app.get("/can-so")
    async def can_so(number: int) -> dict[str, int]:
        return {"number": number}

    with TestClient(app) as client:
        response = client.get("/can-so", params={"number": "không-phải-số"})
    assert response.status_code == 422
    body = response.json()
    assert set(body) == {"code", "message", "request_id"}
    assert body["code"] == "validation_error"
