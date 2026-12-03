"""Kiểm tra cấu hình theo P0-A.2."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import ConfigError, ensure_directories, load_settings
from tests.conftest import make_settings


def test_missing_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ConfigError) as excinfo:
        load_settings(_env_file=None)
    assert "DATABASE_URL" in str(excinfo.value)


def test_invalid_database_url_scheme() -> None:
    with pytest.raises(ConfigError) as excinfo:
        load_settings(_env_file=None, database_url="mysql://localhost/db")
    assert "DATABASE_URL" in str(excinfo.value)


def test_thread_pool_size_must_be_positive() -> None:
    with pytest.raises(ConfigError) as excinfo:
        load_settings(
            _env_file=None,
            database_url="postgresql://localhost:5432/rag_chat_test",
            thread_pool_size=0,
        )
    assert "THREAD_POOL_SIZE" in str(excinfo.value)


def test_model_group_optional(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    assert settings.model_api_base_url is None
    assert settings.model_api_key is None
    assert settings.planner_model is None


def test_empty_model_values_become_none(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, model_api_base_url="", model_api_key="", planner_model="  ")
    assert settings.model_api_base_url is None
    assert settings.model_api_key is None
    assert settings.planner_model is None


def test_invalid_model_base_url(tmp_path: Path) -> None:
    with pytest.raises(ConfigError) as excinfo:
        make_settings(tmp_path, model_api_base_url="ftp://example.test/v1")
    assert "MODEL_API_BASE_URL" in str(excinfo.value)


def test_valid_model_base_url(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, model_api_base_url="https://models.example.test/v1")
    assert settings.model_api_base_url == "https://models.example.test/v1"


def test_api_key_not_in_repr(tmp_path: Path) -> None:
    secret = "test-secret-value-123"
    settings = make_settings(tmp_path, model_api_key=secret)
    assert secret not in repr(settings)
    assert secret not in str(settings.model_dump())
    assert settings.model_api_key is not None
    assert settings.model_api_key.get_secret_value() == secret


def test_error_message_does_not_leak_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    secret = "another-test-secret-456"
    monkeypatch.setenv("MODEL_API_KEY", secret)
    with pytest.raises(ConfigError) as excinfo:
        load_settings(_env_file=None, database_url="postgresql://localhost/db", thread_pool_size=-1)
    assert secret not in str(excinfo.value)


def test_cors_origins_split(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, cors_allowed_origins="http://a.test, http://b.test")
    assert settings.cors_allowed_origins == ["http://a.test", "http://b.test"]
    empty = make_settings(tmp_path, cors_allowed_origins="")
    assert empty.cors_allowed_origins == []


def test_cors_origins_from_env_and_dotenv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost:5432/rag_chat_test")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "http://a.test,http://b.test")
    assert load_settings(_env_file=None).cors_allowed_origins == ["http://a.test", "http://b.test"]

    monkeypatch.delenv("CORS_ALLOWED_ORIGINS")
    env_file = tmp_path / ".env"
    env_file.write_text("CORS_ALLOWED_ORIGINS=http://localhost:5173\n", encoding="utf-8")
    assert load_settings(_env_file=env_file).cors_allowed_origins == ["http://localhost:5173"]


def test_ensure_directories(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    ensure_directories(settings)
    assert settings.chroma_path.is_dir()
    assert settings.temp_dir.is_dir()
    assert settings.uploads_dir.is_dir()


def test_ensure_directories_reports_variable(tmp_path: Path) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("file", encoding="utf-8")
    settings = make_settings(tmp_path, temp_dir=blocker / "sub")
    with pytest.raises(ConfigError) as excinfo:
        ensure_directories(settings)
    assert "TEMP_DIR" in str(excinfo.value)
