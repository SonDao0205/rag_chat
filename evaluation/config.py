"""Cấu hình chạy đánh giá: biến môi trường, kiểm tra thiếu, che khóa trong báo cáo."""

from __future__ import annotations

import os
import platform
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.core.config import ConfigError, Settings, load_settings
from pydantic import SecretStr

from evaluation import REPO_DIR

DEFAULT_DATA_DIR = Path(__file__).resolve().parent / "data"
FIXTURE_DATA_DIR = Path(__file__).resolve().parent / "tests" / "fixtures"
DEFAULT_PRICING = Path(__file__).resolve().parent / "pricing.json"
RESULTS_DIR = Path(__file__).resolve().parent / "results"

DB_ENV = ("EVAL_DATABASE_URL", "TEST_DATABASE_URL")
SCHEMA_PREFIX_ENV = "EVAL_SCHEMA_PREFIX"
BACKEND_MODEL_ENV = {
    "MODEL_API_BASE_URL": "model_api_base_url",
    "MODEL_API_KEY": "model_api_key",
    "PLANNER_MODEL": "planner_model",
    "GENERATOR_MODEL": "generator_model",
    "VALIDATOR_MODEL": "validator_model",
}
JUDGE_ENV = (
    "EVAL_JUDGE_BASE_URL",
    "EVAL_JUDGE_API_KEY",
    "EVAL_JUDGE_MODEL",
    "EVAL_JUDGE_EMBEDDING_MODEL",
)
SECRET_NAMES = ("key", "secret", "password", "token")
MASK = "***"

# Chat không bị giới hạn tốc độ/hạn mức khi đo; thời hạn mỗi request giữ theo đề (20 giây).
EVAL_OVERRIDES: dict[str, Any] = {
    "chat_rate_limit_per_minute": 100_000,
    "chat_daily_quota": 100_000,
    "chat_deadline_seconds": 20.0,
}

PLACEHOLDER_DSN = "postgresql://localhost:5432/placeholder"


class EvalConfigError(Exception):
    """Thiếu cấu hình. Thông báo chỉ nêu tên biến, không bao giờ nêu giá trị."""


def database_url(env: Mapping[str, str] | None = None) -> str:
    source = os.environ if env is None else env
    for name in DB_ENV:
        value = (source.get(name) or "").strip()
        if value:
            return value
    raise EvalConfigError(
        "Thiếu cơ sở dữ liệu cho harness: đặt EVAL_DATABASE_URL (hoặc TEST_DATABASE_URL) trỏ tới "
        "PostgreSQL. Harness tạo schema tạm riêng và xóa khi xong."
    )


def real_mode_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Settings của backend cho chế độ thật; thiếu biến thì ném `EvalConfigError`.

    Đọc từ môi trường (và `backend/.env` nếu có) theo đúng cách backend đọc.
    """
    kwargs: dict[str, Any] = {"database_url": PLACEHOLDER_DSN}
    if env is not None:
        kwargs["_env_file"] = None
        kwargs.update(_from_env(env))
    try:
        settings = load_settings(**kwargs)
    except ConfigError as error:
        raise EvalConfigError(str(error)) from None
    missing = [
        name
        for name, field in BACKEND_MODEL_ENV.items()
        if not _has_value(getattr(settings, field))
    ]
    if missing:
        raise EvalConfigError(
            "Chế độ thật cần đặt các biến môi trường: " + ", ".join(missing) + "."
        )
    return settings


def judge_settings(env: Mapping[str, str] | None = None) -> dict[str, str]:
    source = os.environ if env is None else env
    missing = [name for name in JUDGE_ENV if not (source.get(name) or "").strip()]
    if missing:
        raise EvalConfigError(
            "Chế độ thật cần cấu hình judge Ragas: thiếu " + ", ".join(missing) + "."
        )
    return {name: source[name].strip() for name in JUDGE_ENV}


def _from_env(env: Mapping[str, str]) -> dict[str, Any]:
    return {field: env[name] for name, field in BACKEND_MODEL_ENV.items() if env.get(name)}


def _has_value(value: object) -> bool:
    if isinstance(value, SecretStr):
        return bool(value.get_secret_value().strip())
    return bool(str(value or "").strip())


def is_secret_name(name: str) -> bool:
    lowered = name.lower()
    return any(part in lowered for part in SECRET_NAMES)


def masked_settings(settings: Settings) -> dict[str, Any]:
    """Các trường Settings liên quan tới kết quả đo; khóa và DSN bị che."""
    keep = (
        "model_api_base_url",
        "planner_model",
        "generator_model",
        "validator_model",
        "planner_fallback_model",
        "generator_fallback_model",
        "validator_fallback_model",
        "model_request_timeout_seconds",
        "model_max_retries",
        "chat_deadline_seconds",
        "retrieval_tau1",
        "validator_tau2",
        "thread_pool_size",
        "clarification_ttl_minutes",
    )
    result: dict[str, Any] = {name: getattr(settings, name) for name in keep}
    base = result["model_api_base_url"]
    result["model_api_base_url"] = _mask_url(base) if base else None
    result["model_api_key"] = MASK if _has_value(settings.model_api_key) else None
    return result


def _mask_url(url: str) -> str:
    """Chỉ giữ scheme và host; bỏ đường dẫn, query, thông tin đăng nhập."""
    from urllib.parse import urlsplit

    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.hostname or MASK}" + (f":{parts.port}" if parts.port else "")


def machine_info() -> dict[str, Any]:
    return {
        "python": sys.version.split()[0],
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor() or None,
        "cpu_count": os.cpu_count(),
    }


@dataclass(frozen=True, slots=True)
class RunConfig:
    split: str
    label: str
    mock: bool
    latency_runs: int
    data_dir: Path
    pricing_path: Path
    out_dir: Path
    seed: int
    schema_prefix: str

    @property
    def mode(self) -> str:
        return "mock" if self.mock else "real"


def schema_prefix(env: Mapping[str, str] | None = None) -> str:
    source = os.environ if env is None else env
    prefix = (source.get(SCHEMA_PREFIX_ENV) or "eval_").strip()
    if not prefix.replace("_", "").isalnum() or not prefix[0].isalpha():
        raise EvalConfigError(
            f"{SCHEMA_PREFIX_ENV} chỉ gồm chữ, số, dấu gạch dưới và bắt đầu bằng chữ."
        )
    return prefix.lower()


__all__ = [
    "DEFAULT_DATA_DIR",
    "DEFAULT_PRICING",
    "EVAL_OVERRIDES",
    "FIXTURE_DATA_DIR",
    "REPO_DIR",
    "RESULTS_DIR",
    "EvalConfigError",
    "RunConfig",
    "database_url",
    "judge_settings",
    "machine_info",
    "masked_settings",
    "real_mode_settings",
    "schema_prefix",
]
