"""Khách gọi mô hình ngôn ngữ qua API tương thích OpenAI.

Chữ ký ổn định cho các nhóm khác (sinh câu trả lời, kiểm chứng) dùng:

    await client.complete(role, messages, response_format=None, deadline=None, request_id=None)

- `role`: `ModelRole.PLANNER | GENERATOR | VALIDATOR`, chọn tên mô hình trong cấu hình.
- `messages`: danh sách `ChatMessage`; mọi nội dung được che PII trước khi gửi.
- `response_format`: `"json"` bắt buộc phản hồi là JSON hợp lệ.
- `deadline`: mốc tuyệt đối theo `time.monotonic()`; không gọi hay chờ quá mốc này.
- Kết quả là `ModelReply`; mọi lỗi đều là lớp con của `ModelError`.

Chính sách thử lại: chỉ thử lại lỗi mạng, timeout, 429 và 5xx, tối đa `model_max_retries`
lần với độ trễ ngắn. Hết lượt thử thì chuyển sang mô hình dự phòng của vai trò (nếu có);
429 chuyển sang dự phòng ngay. Khóa API chỉ được đọc khi dựng header Authorization và
không bao giờ xuất hiện trong log, thông báo lỗi hay `repr`.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable, Sequence
from typing import Any, Protocol

import httpx

from app.core.config import Settings
from app.models.errors import (
    ModelBadResponse,
    ModelDeadlineExceeded,
    ModelError,
    ModelNotConfigured,
    ModelTimeout,
    ModelUnavailable,
)
from app.models.pii import mask_pii
from app.models.types import ChatMessage, ModelReply, ModelRole, ResponseFormat

logger = logging.getLogger(__name__)

_BACKOFF_BASE_SECONDS = 0.2
_RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})


class ModelClient(Protocol):
    """Giao diện mà planner, generator và validator phụ thuộc vào."""

    async def complete(
        self,
        role: ModelRole,
        messages: Sequence[ChatMessage],
        *,
        response_format: ResponseFormat | None = None,
        deadline: float | None = None,
        request_id: str | None = None,
    ) -> ModelReply: ...


class HttpModelClient:
    """Cài đặt `ModelClient` bằng httpx; `transport` cho phép thay bằng giả lập trong test."""

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._base_url = settings.model_api_base_url
        self._api_key = settings.model_api_key
        self._models: dict[ModelRole, tuple[str | None, str | None]] = {
            ModelRole.PLANNER: (settings.planner_model, settings.planner_fallback_model),
            ModelRole.GENERATOR: (settings.generator_model, settings.generator_fallback_model),
            ModelRole.VALIDATOR: (settings.validator_model, settings.validator_fallback_model),
        }
        self._request_timeout = settings.model_request_timeout_seconds
        self._max_retries = settings.model_max_retries
        self._transport = transport
        self._clock = clock
        self._sleep = sleep

    def __repr__(self) -> str:
        return f"HttpModelClient(base_url={self._base_url!r})"

    async def complete(
        self,
        role: ModelRole,
        messages: Sequence[ChatMessage],
        *,
        response_format: ResponseFormat | None = None,
        deadline: float | None = None,
        request_id: str | None = None,
    ) -> ModelReply:
        base_url, api_key = self._require_connection()
        primary, fallback = self._models[role]
        if not primary:
            raise ModelNotConfigured()
        payload_messages = [
            {"role": message.role, "content": mask_pii(message.content)} for message in messages
        ]
        candidates = [(primary, False)]
        if fallback and fallback != primary:
            candidates.append((fallback, True))

        last_error: ModelError | None = None
        for model, used_fallback in candidates:
            try:
                return await self._complete_with_retries(
                    base_url=base_url,
                    api_key=api_key,
                    role=role,
                    model=model,
                    messages=payload_messages,
                    response_format=response_format,
                    deadline=deadline,
                    request_id=request_id,
                    used_fallback=used_fallback,
                    has_fallback=not used_fallback and len(candidates) > 1,
                )
            except (ModelUnavailable, ModelTimeout) as exc:
                last_error = exc
        assert last_error is not None
        raise last_error

    async def list_models(
        self, *, deadline: float | None = None, request_id: str | None = None
    ) -> list[str]:
        """Danh sách id mô hình máy chủ đang phục vụ (GET /models)."""
        base_url, api_key = self._require_connection()
        started = self._clock()
        response = await self._send(
            "GET",
            f"{base_url}/models",
            api_key=api_key,
            body=None,
            deadline=deadline,
        )
        self._log(request_id, "list_models", response.status_code, started, 1)
        data = self._decode_json(response)
        items = data.get("data") if isinstance(data, dict) else None
        if not isinstance(items, list):
            raise ModelBadResponse()
        return [
            item["id"]
            for item in items
            if isinstance(item, dict) and isinstance(item.get("id"), str)
        ]

    def _require_connection(self) -> tuple[str, str]:
        if not self._base_url or self._api_key is None:
            raise ModelNotConfigured()
        api_key = self._api_key.get_secret_value()
        if not api_key:
            raise ModelNotConfigured()
        return self._base_url.rstrip("/"), api_key

    async def _complete_with_retries(
        self,
        *,
        base_url: str,
        api_key: str,
        role: ModelRole,
        model: str,
        messages: list[dict[str, str]],
        response_format: ResponseFormat | None,
        deadline: float | None,
        request_id: str | None,
        used_fallback: bool,
        has_fallback: bool,
    ) -> ModelReply:
        body: dict[str, Any] = {"model": model, "messages": messages}
        if response_format == "json":
            body["response_format"] = {"type": "json_object"}
        attempts = self._max_retries + 1
        for attempt in range(1, attempts + 1):
            started = self._clock()
            try:
                response = await self._send(
                    "POST",
                    f"{base_url}/chat/completions",
                    api_key=api_key,
                    body=body,
                    deadline=deadline,
                )
            except ModelDeadlineExceeded:
                raise
            except (ModelTimeout, ModelUnavailable) as exc:
                self._log(request_id, role.value, exc.status_code, started, attempt)
                if attempt == attempts or not await self._backoff(attempt, deadline):
                    raise
                continue
            self._log(request_id, role.value, response.status_code, started, attempt)
            if response.status_code in _RETRYABLE_STATUS:
                error = ModelUnavailable(
                    f"Máy chủ mô hình trả về mã {response.status_code}.",
                    status_code=response.status_code,
                )
                rate_limited = response.status_code == 429
                if attempt == attempts or (rate_limited and has_fallback):
                    raise error
                if not await self._backoff(attempt, deadline):
                    raise error
                continue
            if response.status_code >= 400:
                raise ModelUnavailable(
                    f"Máy chủ mô hình từ chối yêu cầu với mã {response.status_code}.",
                    status_code=response.status_code,
                )
            content = self._extract_content(response, response_format)
            return ModelReply(
                content=content,
                model=model,
                role=role,
                used_fallback=used_fallback,
                duration_ms=int((self._clock() - started) * 1000),
            )
        raise ModelUnavailable()  # pragma: no cover - vòng lặp luôn trả hoặc ném

    async def _send(
        self,
        method: str,
        url: str,
        *,
        api_key: str,
        body: dict[str, Any] | None,
        deadline: float | None,
    ) -> httpx.Response:
        timeout = self._request_timeout
        if deadline is not None:
            remaining = deadline - self._clock()
            if remaining <= 0:
                raise ModelDeadlineExceeded()
            timeout = min(timeout, remaining)
        headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}
        try:
            async with httpx.AsyncClient(transport=self._transport, timeout=timeout) as http:
                return await http.request(method, url, headers=headers, json=body)
        except httpx.TimeoutException:
            raise ModelTimeout() from None
        except httpx.HTTPError as exc:
            # Chỉ ghi tên lớp lỗi: thông điệp httpx có thể chứa địa chỉ hay header.
            logger.warning("model_transport_error type=%s", type(exc).__name__)
            raise ModelUnavailable() from None

    async def _backoff(self, attempt: int, deadline: float | None) -> bool:
        """Chờ trước lần thử kế; trả False nếu không còn thời gian để thử lại."""
        delay = _BACKOFF_BASE_SECONDS * (2 ** (attempt - 1))
        if deadline is not None and deadline - self._clock() <= delay:
            return False
        await self._sleep(delay)
        return True

    @staticmethod
    def _decode_json(response: httpx.Response) -> Any:
        try:
            return response.json()
        except ValueError:
            raise ModelBadResponse() from None

    def _extract_content(
        self, response: httpx.Response, response_format: ResponseFormat | None
    ) -> str:
        data = self._decode_json(response)
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise ModelBadResponse() from None
        if not isinstance(content, str) or not content.strip():
            raise ModelBadResponse()
        if response_format == "json":
            try:
                json.loads(content)
            except ValueError:
                raise ModelBadResponse("Mô hình không trả về JSON hợp lệ.") from None
        return content

    def _log(
        self,
        request_id: str | None,
        role: str,
        status_code: int | None,
        started: float,
        attempt: int,
    ) -> None:
        """Chỉ ghi request_id, vai trò, thời lượng và mã trạng thái; không ghi nội dung."""
        logger.info(
            "model_call request_id=%s role=%s attempt=%d status=%s duration_ms=%d",
            request_id,
            role,
            attempt,
            status_code,
            int((self._clock() - started) * 1000),
        )
