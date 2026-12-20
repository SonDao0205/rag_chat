"""Gọi `POST /chat` qua ứng dụng thật, ghi trạng thái, trích dẫn, ngữ cảnh và thời gian.

Giới hạn dữ liệu: API không trả các đoạn ngữ cảnh đã đưa cho Generator, nên `contexts` lấy từ
`citations[].excerpt`. Chỉ những đoạn được trích mới có mặt, vì vậy Context Precision/Recall
bị đo thấp hơn thực tế khi mô hình không trích hết đoạn đã nhận.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from typing import Any

from evaluation.dataset import Sample
from evaluation.harness import EvalApp
from evaluation.records import ANSWERED, CLARIFICATION, ERROR, REFUSED, Outcome, Turn

DEFAULT_SUPPLEMENT = "Khóa 2022"
STATUS_OK = {ANSWERED, REFUSED, CLARIFICATION}


def supplement_for(sample: Sample) -> str:
    """Câu bổ sung khi hệ thống hỏi làm rõ: ưu tiên trường `supplement` của mẫu, rồi khóa của
    persona, cuối cùng là `DEFAULT_SUPPLEMENT`."""
    if sample.supplement:
        return sample.supplement[:500]
    if sample.persona.cohort:
        return f"Khóa {sample.persona.cohort.lstrip('Kk')}"
    return DEFAULT_SUPPLEMENT


def _post(app: EvalApp, sample: Sample, body: dict[str, Any]) -> tuple[Turn, dict[str, Any]]:
    started = time.perf_counter()
    try:
        response = app.client.post("/chat", json=body, headers=app.headers(sample.persona))
    except Exception:
        elapsed = time.perf_counter() - started
        return Turn(elapsed, ERROR, 0, "client_exception"), {}
    elapsed = time.perf_counter() - started
    try:
        payload = response.json()
    except ValueError:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    status = payload.get("status")
    if response.status_code == 200 and status in STATUS_OK:
        return Turn(elapsed, str(status), 200, None, "clarification_id" in body), payload
    return Turn(
        elapsed, ERROR, response.status_code, str(payload.get("code") or "unknown")
    ), payload


def _collect(payload: dict[str, Any]) -> tuple[str, list[dict[str, Any]], list[str]]:
    citations = [c for c in payload.get("citations") or [] if isinstance(c, dict)]
    contexts = [str(c["excerpt"]) for c in citations if c.get("excerpt")]
    return str(payload.get("answer") or ""), citations, contexts


def ask(app: EvalApp, sample: Sample) -> Outcome:
    """Một mẫu: hỏi; nếu bị hỏi làm rõ thì bổ sung một lần."""
    first, payload = _post(app, sample, {"question": sample.question})
    turns = [first]
    final = first.status
    if first.status == CLARIFICATION:
        follow, payload = _post(
            app,
            sample,
            {
                "clarification_id": payload.get("clarification_id"),
                "supplement": supplement_for(sample),
                "session_id": payload.get("session_id"),
            },
        )
        turns.append(follow)
        final = follow.status
    answer, citations, contexts = _collect(payload) if final == ANSWERED else ("", [], [])
    return Outcome(
        sample_id=sample.sample_id,
        category=sample.category,
        expected_behavior=sample.expected_behavior,
        first_status=first.status,
        final_status=final,
        answer=answer,
        citations=citations,
        contexts=contexts,
        turns=turns,
    )


def run_samples(
    app: EvalApp,
    samples: Sequence[Sample],
    *,
    progress: Callable[[int, int], None] | None = None,
) -> dict[str, Outcome]:
    outcomes: dict[str, Outcome] = {}
    for index, sample in enumerate(samples, start=1):
        outcomes[sample.sample_id] = ask(app, sample)
        if progress:
            progress(index, len(samples))
    return outcomes


def latency_series(
    app: EvalApp, samples: Sequence[Sample], runs: int
) -> tuple[list[float], list[str]]:
    """`runs` lượt tuần tự, xoay vòng qua `samples`. Trả (giây mỗi lượt gọi, trạng thái mỗi lượt).

    Mỗi lượt gọi `/chat` tính một mốc đo; mẫu có bước làm rõ tính hai mốc (đúng với số request
    thật). Thời gian là đầu-cuối trong tiến trình qua TestClient, chưa gồm mạng thật.
    """
    seconds: list[float] = []
    statuses: list[str] = []
    if not samples or runs <= 0:
        return seconds, statuses
    for index in range(runs):
        outcome = ask(app, samples[index % len(samples)])
        seconds.extend(t.seconds for t in outcome.turns)
        statuses.extend(t.status for t in outcome.turns)
    return seconds, statuses
