"""Cấu hình backend đọc từ biến môi trường và tệp backend/.env.

Tên biến cố định để các phase sau dùng chung. Nhóm MODEL_* tùy chọn ở
Phase 00, để trống được. P3-A sẽ chuyển sang bắt buộc. Không ghi giá trị
bí mật vào repo, log hay thông báo lỗi.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class ConfigError(Exception):
    """Cấu hình thiếu hoặc sai. Thông báo chỉ nêu tên biến, không nêu giá trị."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str
    chroma_path: Path = Path(".var/chroma")
    temp_dir: Path = Path(".var/tmp")
    uploads_dir: Path = Path(".var/uploads")
    thread_pool_size: int = Field(default=4, gt=0)
    cors_allowed_origins: Annotated[list[str], NoDecode] = Field(default_factory=list)

    auth_jwt_secret: SecretStr | None = None
    auth_cookie_secure: bool = False

    model_api_base_url: str | None = None
    model_api_key: SecretStr | None = None
    planner_model: str | None = None
    generator_model: str | None = None
    validator_model: str | None = None
    evaluator_model: str | None = None

    @field_validator("database_url")
    @classmethod
    def _check_database_url(cls, value: str) -> str:
        if not value.startswith(("postgresql://", "postgres://")):
            raise ValueError(
                "phải là PostgreSQL DSN, ví dụ postgresql://localhost:5432/rag_chat_dev"
            )
        return value

    @field_validator("chroma_path", "temp_dir", "uploads_dir")
    @classmethod
    def _resolve_path(cls, value: Path) -> Path:
        return value if value.is_absolute() else BACKEND_DIR / value

    @field_validator("cors_allowed_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator(
        "model_api_base_url",
        "model_api_key",
        "auth_jwt_secret",
        "planner_model",
        "generator_model",
        "validator_model",
        "evaluator_model",
        mode="before",
    )
    @classmethod
    def _empty_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("model_api_base_url")
    @classmethod
    def _check_model_base_url(cls, value: str | None) -> str | None:
        if value is not None:
            parts = urlsplit(value)
            if parts.scheme not in ("http", "https") or not parts.netloc:
                raise ValueError("phải là URL http/https đầy đủ (đã gồm tiền tố /v1)")
        return value


def load_settings(**overrides: Any) -> Settings:
    """Đọc cấu hình, gom lỗi thành thông báo rõ tên biến mà không in giá trị."""
    try:
        return Settings(**overrides)
    except ValidationError as exc:
        details = []
        for error in exc.errors():
            name = ".".join(str(part) for part in error["loc"]).upper()
            details.append(f"{name}: {error['msg']}")
        raise ConfigError("Cấu hình không hợp lệ:\n- " + "\n- ".join(details)) from None


def ensure_directories(settings: Settings) -> None:
    """Tạo CHROMA_PATH, TEMP_DIR, UPLOADS_DIR nếu chưa có, báo lỗi rõ khi thất bại."""
    for label, path in (
        ("CHROMA_PATH", settings.chroma_path),
        ("TEMP_DIR", settings.temp_dir),
        ("UPLOADS_DIR", settings.uploads_dir),
    ):
        try:
            path.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise ConfigError(
                f"Không tạo được thư mục cho {label} ({path}): {exc.strerror}"
            ) from None
