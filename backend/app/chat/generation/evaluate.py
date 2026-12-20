"""Script đo Generator: độ đúng số liệu, độ hợp lệ trích dẫn, độ trễ.

Chạy với phản hồi giả lập (không mạng):
    python -m app.chat.generation.evaluate --mock

Chạy thật với endpoint mô hình: cung cấp một hàm tạo `ModelPort` đã cấu hình khóa
qua biến môi trường, ví dụ `mypkg.wiring:build_model_port`:
    python -m app.chat.generation.evaluate --factory mypkg.wiring:build_model_port \\
        --cases duong_dan/bo_cau_hoi.json --model-label ten-mo-hinh

Tệp cases là danh sách {question, sources[{chunk_id, title, version, text, page, section}],
expected_numbers, mock_reply}. Kết quả in ra JSON. Chế độ mock chỉ kiểm đường xử lý,
KHÔNG phải số đo chất lượng của mô hình thật: kết quả thật chưa chạy trên endpoint thật.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib
import json
import math
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.chat.generation.errors import DraftFormatError
from app.chat.generation.generator import Generator
from app.chat.generation.numbers import extract_numbers
from app.chat.generation.ports import ModelCallError, ModelPort
from app.retrieval.types import Candidate, Scores

DEFAULT_CASES = Path(__file__).with_name("eval_cases.json")


@dataclass(frozen=True)
class _Reply:
    content: str


class ScriptedModel:
    """ModelPort giả: trả `mock_reply` của từng ca theo thứ tự gọi."""

    def __init__(self, replies: Sequence[Mapping[str, Any]]) -> None:
        self._replies = list(replies)
        self._next = 0

    async def complete(
        self,
        role: str,
        messages: Sequence[Mapping[str, str]],
        *,
        response_format: Mapping[str, str] | None = None,
        deadline: float | None = None,
    ) -> _Reply:
        reply = self._replies[self._next]
        self._next += 1
        return _Reply(json.dumps(reply, ensure_ascii=False))


def _candidate(source: Mapping[str, Any]) -> Candidate:
    return Candidate(
        chunk_id=str(source["chunk_id"]),
        version_id=f"ver_{source['chunk_id']}",
        doc_id=f"doc_{source['chunk_id']}",
        version=str(source.get("version", "1")),
        title=str(source.get("title", "")),
        access_role="student",
        group_context_enabled=True,
        doc_context_enabled=True,
        text=str(source["text"]),
        page=source.get("page"),
        section=source.get("section"),
        paragraph=None,
        effective_date=None,
        expires_on=None,
        file_url=None,
        scores=Scores(dense=None, bm25=None, rrf=0.0, rerank=0.0),
    )


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = max(0, math.ceil(fraction * len(ordered)) - 1)
    return ordered[index]


async def evaluate(
    model: ModelPort, cases: Sequence[Mapping[str, Any]], *, model_label: str
) -> dict[str, Any]:
    generator = Generator(model, model_label=model_label)
    latencies: list[float] = []
    number_hits = number_total = 0
    valid = failed_format = failed_call = 0
    for case in cases:
        sources = [_candidate(item) for item in case["sources"]]
        started = time.monotonic()
        try:
            draft = await generator.generate(str(case["question"]), sources)
        except DraftFormatError:
            failed_format += 1
            latencies.append(time.monotonic() - started)
            continue
        except ModelCallError:
            failed_call += 1
            latencies.append(time.monotonic() - started)
            continue
        latencies.append(time.monotonic() - started)
        valid += 1
        found = extract_numbers(draft.answer_markdown)
        for number in case.get("expected_numbers", []):
            number_total += 1
            number_hits += 1 if number in found else 0
    total = len(cases)
    return {
        "cases": total,
        "valid_drafts": valid,
        "citation_validity": valid / total if total else None,
        "format_errors": failed_format,
        "model_errors": failed_call,
        "number_accuracy": number_hits / number_total if number_total else None,
        "latency_seconds": {
            "p50": _percentile(latencies, 0.5) if latencies else None,
            "p95": _percentile(latencies, 0.95) if latencies else None,
        },
    }


def _load_factory(path: str) -> ModelPort:
    module_name, _, attribute = path.partition(":")
    if not module_name or not attribute:
        raise SystemExit("--factory phải có dạng module:hàm")
    factory = getattr(importlib.import_module(module_name), attribute)
    port: ModelPort = factory()
    return port


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Đo chất lượng Generator")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--mock", action="store_true", help="dùng mock_reply, không gọi mạng")
    parser.add_argument("--factory", help="module:hàm trả ModelPort thật")
    parser.add_argument("--model-label", default="mock-generator-v1")
    args = parser.parse_args(argv)
    if args.mock == bool(args.factory):
        parser.error("chọn đúng một trong --mock hoặc --factory")
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    model: ModelPort = (
        ScriptedModel([case["mock_reply"] for case in cases])
        if args.mock
        else _load_factory(args.factory)
    )
    report = asyncio.run(evaluate(model, cases, model_label=args.model_label))
    report["mode"] = "mock" if args.mock else "endpoint"
    if args.mock:
        report["note"] = "chưa chạy trên endpoint thật; số liệu mock chỉ kiểm đường xử lý"
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
