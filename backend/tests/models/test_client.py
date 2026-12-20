"""Test khách gọi mô hình bằng httpx.MockTransport, không dùng mạng thật."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from app.models import (
    ChatMessage,
    HttpModelClient,
    ModelBadResponse,
    ModelDeadlineExceeded,
    ModelNotConfigured,
    ModelRole,
    ModelTimeout,
    ModelUnavailable,
)
from tests.conftest import make_settings

API_KEY = "sk-test-bi-mat-123456"
Handler = Callable[[httpx.Request], httpx.Response]


def ok(content: str = "xin chào") -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


class Harness:
    def __init__(self, tmp_path: Path, handler: Handler, **overrides: object) -> None:
        self.requests: list[httpx.Request] = []
        self.sleeps: list[float] = []
        self.now = 1000.0

        def recording(request: httpx.Request) -> httpx.Response:
            self.requests.append(request)
            return handler(request)

        values: dict[str, object] = {
            "model_api_base_url": "http://monback.test/v1",
            "model_api_key": API_KEY,
            "planner_model": "planner-a",
            "planner_fallback_model": "planner-b",
            "generator_model": "gen-a",
            "validator_model": "val-a",
        }
        values.update(overrides)
        self.client = HttpModelClient(
            make_settings(tmp_path, **values),
            transport=httpx.MockTransport(recording),
            clock=lambda: self.now,
            sleep=self._sleep,
        )

    async def _sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)

    def models_sent(self) -> list[str]:
        return [json.loads(r.content)["model"] for r in self.requests if r.method == "POST"]


MESSAGES = [ChatMessage("user", "Điều kiện tốt nghiệp?")]


def run[T](coro: object) -> T:
    return asyncio.run(coro)  # type: ignore[arg-type]


def test_success_returns_reply_and_sends_bearer(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda _r: ok("trả lời"))
    reply = run(harness.client.complete(ModelRole.GENERATOR, MESSAGES))
    assert reply.content == "trả lời"
    assert reply.model == "gen-a"
    assert reply.used_fallback is False
    request = harness.requests[0]
    assert request.url == "http://monback.test/v1/chat/completions"
    assert request.headers["Authorization"] == f"Bearer {API_KEY}"
    assert json.loads(request.content)["messages"] == [
        {"role": "user", "content": "Điều kiện tốt nghiệp?"}
    ]


def test_pii_is_masked_before_sending(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda _r: ok())
    run(
        harness.client.complete(
            ModelRole.PLANNER,
            [ChatMessage("user", "Em B21DCCN001 sđt 0912345678 hỏi về 123/QĐ-HV")],
        )
    )
    sent = json.loads(harness.requests[0].content)["messages"][0]["content"]
    assert "B21DCCN001" not in sent
    assert "0912345678" not in sent
    assert "123/QĐ-HV" in sent


def test_json_mode_sets_response_format_and_validates(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda _r: ok('{"a": 1}'))
    reply = run(harness.client.complete(ModelRole.PLANNER, MESSAGES, response_format="json"))
    assert json.loads(reply.content) == {"a": 1}
    assert json.loads(harness.requests[0].content)["response_format"] == {"type": "json_object"}


def test_json_mode_rejects_non_json(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda _r: ok("không phải json"))
    with pytest.raises(ModelBadResponse):
        run(harness.client.complete(ModelRole.PLANNER, MESSAGES, response_format="json"))


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, content=b"<html>not json"),
        httpx.Response(200, json={}),
        httpx.Response(200, json={"choices": []}),
        httpx.Response(200, json={"choices": [{"message": {}}]}),
        httpx.Response(200, json={"choices": [{"message": {"content": "  "}}]}),
        httpx.Response(200, json={"choices": [{"message": {"content": None}}]}),
        httpx.Response(200, json=[1, 2]),
    ],
)
def test_malformed_response_is_bad_response_without_retry(
    tmp_path: Path, response: httpx.Response
) -> None:
    harness = Harness(tmp_path, lambda _r: response)
    with pytest.raises(ModelBadResponse):
        run(harness.client.complete(ModelRole.GENERATOR, MESSAGES))
    assert len(harness.requests) == 1


def test_5xx_retries_then_succeeds(tmp_path: Path) -> None:
    calls = iter([httpx.Response(503), ok("lần hai")])
    harness = Harness(tmp_path, lambda _r: next(calls))
    reply = run(harness.client.complete(ModelRole.PLANNER, MESSAGES))
    assert reply.content == "lần hai"
    assert reply.used_fallback is False
    assert harness.models_sent() == ["planner-a", "planner-a"]
    assert len(harness.sleeps) == 1


def test_retries_exhausted_then_fallback_model(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if json.loads(request.content)["model"] == "planner-a":
            return httpx.Response(500)
        return ok("dự phòng")

    harness = Harness(tmp_path, handler)
    reply = run(harness.client.complete(ModelRole.PLANNER, MESSAGES))
    assert reply.used_fallback is True
    assert reply.model == "planner-b"
    assert harness.models_sent() == ["planner-a", "planner-a", "planner-b"]


def test_rate_limit_goes_straight_to_fallback(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if json.loads(request.content)["model"] == "planner-a":
            return httpx.Response(429)
        return ok()

    harness = Harness(tmp_path, handler)
    reply = run(harness.client.complete(ModelRole.PLANNER, MESSAGES))
    assert reply.used_fallback is True
    assert harness.models_sent() == ["planner-a", "planner-b"]


def test_rate_limit_without_fallback_retries_then_unavailable(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda _r: httpx.Response(429))
    with pytest.raises(ModelUnavailable) as caught:
        run(harness.client.complete(ModelRole.GENERATOR, MESSAGES))
    assert caught.value.status_code == 429
    assert len(harness.requests) == 2


def test_both_models_down_raises_unavailable(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda _r: httpx.Response(502))
    with pytest.raises(ModelUnavailable):
        run(harness.client.complete(ModelRole.PLANNER, MESSAGES))
    assert harness.models_sent() == ["planner-a", "planner-a", "planner-b", "planner-b"]


def test_zero_retries_means_single_attempt(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda _r: httpx.Response(500), model_max_retries=0)
    with pytest.raises(ModelUnavailable):
        run(harness.client.complete(ModelRole.GENERATOR, MESSAGES))
    assert len(harness.requests) == 1


def test_client_error_is_not_retried(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda _r: httpx.Response(401, json={"error": "sk-leak"}))
    with pytest.raises(ModelUnavailable) as caught:
        run(harness.client.complete(ModelRole.GENERATOR, MESSAGES))
    assert caught.value.status_code == 401
    assert "sk-leak" not in str(caught.value)
    assert len(harness.requests) == 1


def test_timeout_maps_to_model_timeout(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("chậm", request=request)

    harness = Harness(tmp_path, handler)
    with pytest.raises(ModelTimeout):
        run(harness.client.complete(ModelRole.GENERATOR, MESSAGES))
    assert len(harness.requests) == 2


def test_timeout_on_primary_uses_fallback(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if json.loads(request.content)["model"] == "planner-a":
            raise httpx.ConnectTimeout("chậm", request=request)
        return ok()

    harness = Harness(tmp_path, handler)
    reply = run(harness.client.complete(ModelRole.PLANNER, MESSAGES))
    assert reply.used_fallback is True


def test_network_error_maps_to_unavailable(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused http://monback.test", request=request)

    harness = Harness(tmp_path, handler)
    with pytest.raises(ModelUnavailable) as caught:
        run(harness.client.complete(ModelRole.GENERATOR, MESSAGES))
    assert "monback" not in str(caught.value)


def test_expired_deadline_makes_no_request(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda _r: ok())
    with pytest.raises(ModelDeadlineExceeded):
        run(harness.client.complete(ModelRole.PLANNER, MESSAGES, deadline=harness.now - 1))
    assert harness.requests == []


def test_deadline_stops_retry_when_backoff_does_not_fit(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda _r: httpx.Response(500))
    with pytest.raises(ModelUnavailable):
        run(harness.client.complete(ModelRole.GENERATOR, MESSAGES, deadline=harness.now + 0.1))
    assert len(harness.requests) == 1
    assert harness.sleeps == []


def test_deadline_exhausted_between_primary_and_fallback(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        harness.now += 10
        return httpx.Response(500)

    harness = Harness(tmp_path, handler, model_max_retries=0)
    with pytest.raises(ModelDeadlineExceeded):
        run(harness.client.complete(ModelRole.PLANNER, MESSAGES, deadline=harness.now + 5))
    assert harness.models_sent() == ["planner-a"]


def test_request_timeout_is_capped_by_deadline(tmp_path: Path) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return ok()

    harness = Harness(tmp_path, handler, model_request_timeout_seconds=15.0)
    run(harness.client.complete(ModelRole.PLANNER, MESSAGES, deadline=harness.now + 2.0))
    assert seen[0].extensions["timeout"]["read"] == pytest.approx(2.0)


@pytest.mark.parametrize(
    "overrides",
    [
        {"model_api_base_url": None},
        {"model_api_key": None},
        {"generator_model": None},
    ],
)
def test_missing_config_raises_not_configured_at_call_time(
    tmp_path: Path, overrides: dict[str, object]
) -> None:
    harness = Harness(tmp_path, lambda _r: ok(), **overrides)
    with pytest.raises(ModelNotConfigured):
        run(harness.client.complete(ModelRole.GENERATOR, MESSAGES))
    assert harness.requests == []


def test_construction_without_any_config_is_allowed(tmp_path: Path) -> None:
    HttpModelClient(make_settings(tmp_path))


def test_list_models(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url == "http://monback.test/v1/models"
        return httpx.Response(200, json={"data": [{"id": "m1"}, {"id": "m2"}, {"x": 1}]})

    harness = Harness(tmp_path, handler)
    assert run(harness.client.list_models()) == ["m1", "m2"]


def test_list_models_bad_body(tmp_path: Path) -> None:
    harness = Harness(tmp_path, lambda _r: httpx.Response(200, json={"data": "x"}))
    with pytest.raises(ModelBadResponse):
        run(harness.client.list_models())


def test_api_key_never_in_logs_errors_or_repr(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if json.loads(request.content)["model"] == "planner-a":
            raise httpx.ConnectError(f"boom {request.headers['Authorization']}", request=request)
        return httpx.Response(500, text=f"echo {API_KEY}")

    harness = Harness(tmp_path, handler)
    with caplog.at_level(logging.DEBUG):
        with pytest.raises(ModelUnavailable) as caught:
            run(
                harness.client.complete(
                    ModelRole.PLANNER,
                    [ChatMessage("user", "nội dung bí mật của người dùng")],
                    request_id="req-1",
                )
            )
    for text in (caplog.text, str(caught.value), repr(caught.value), repr(harness.client)):
        assert API_KEY not in text
        assert "nội dung bí mật" not in text
    assert "req-1" in caplog.text
    assert "role=planner" in caplog.text
