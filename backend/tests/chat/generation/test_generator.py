"""Generator với mô hình giả: chuẩn hóa bản nháp, trích dẫn, số liệu, lỗi định kiểu."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import pytest

from app.chat.generation import (
    DraftFormatError,
    Generator,
    ModelCallError,
    extract_numbers,
    missing_numbers,
)
from app.chat.generation.evaluate import ScriptedModel, evaluate, main
from app.retrieval.types import Candidate, Scores

HOC_PHI = "Mức học phí là 1.200.000 đồng mỗi tín chỉ."
TIN_CHI = "Sinh viên cần tích lũy đủ 120 tín chỉ để xét tốt nghiệp."


def candidate(chunk_id: str, text: str) -> Candidate:
    return Candidate(
        chunk_id=chunk_id,
        version_id=f"ver_{chunk_id}",
        doc_id=f"doc_{chunk_id}",
        version="2026.1",
        title="Quy chế mẫu",
        access_role="student",
        group_context_enabled=True,
        doc_context_enabled=True,
        text=text,
        page=3,
        section="Điều 4",
        paragraph=None,
        effective_date=None,
        expires_on=None,
        file_url=None,
        scores=Scores(dense=None, bm25=None, rrf=0.0, rerank=0.9),
    )


SOURCES = [candidate("chk_1", HOC_PHI), candidate("chk_2", TIN_CHI)]


@dataclass
class Reply:
    content: str


@dataclass
class FakeModel:
    content: str = ""
    error: Exception | None = None
    calls: list[dict[str, Any]] = field(default_factory=list)

    async def complete(
        self,
        role: str,
        messages: Sequence[Mapping[str, str]],
        *,
        response_format: Mapping[str, str] | None = None,
        deadline: float | None = None,
    ) -> Reply:
        self.calls.append(
            {"role": role, "messages": messages, "format": response_format, "deadline": deadline}
        )
        if self.error is not None:
            raise self.error
        return Reply(self.content)


def reply(answer: str, claims: list[dict[str, Any]]) -> str:
    return json.dumps({"answer": answer, "claims": claims}, ensure_ascii=False)


GOOD = reply(
    "Học phí là 1.200.000 đồng mỗi tín chỉ [1] và cần 120 tín chỉ [2].",
    [
        {"text": "Học phí là 1.200.000 đồng mỗi tín chỉ", "sources": [1]},
        {"text": "Cần 120 tín chỉ để tốt nghiệp", "sources": [2]},
    ],
)


def run(model: FakeModel, sources: list[Candidate] | None = None) -> Any:
    generator = Generator(
        model,
        model_label="mock-generator-v1",
        clock=lambda: datetime(2026, 12, 3, 2, 10, 5, tzinfo=UTC),
    )
    return asyncio.run(generator.generate("Học phí?", sources or SOURCES, deadline=123.0))


def test_builds_contract_draft_and_sends_vietnamese_prompt() -> None:
    model = FakeModel(GOOD)

    draft = run(model)

    payload = draft.as_payload()
    assert set(payload) == {
        "draft_id",
        "answer_markdown",
        "claims",
        "context_chunk_ids",
        "model",
        "generated_at",
    }
    assert payload["generated_at"] == "2026-12-03T02:10:05Z"
    assert payload["model"] == "mock-generator-v1"
    assert payload["context_chunk_ids"] == ["chk_1", "chk_2"]
    assert payload["claims"][0]["citation_ids"] == ["cit_01"]
    assert payload["claims"][1]["citation_ids"] == ["cit_02"]
    assert draft.citation_chunks == {"cit_01": "chk_1", "cit_02": "chk_2"}
    call = model.calls[0]
    assert call["role"] == "generator" and call["deadline"] == 123.0
    assert call["format"] == {"type": "json_object"}
    user = call["messages"][1]["content"]
    assert HOC_PHI in user and "NGUỒN 2" in user and "Học phí?" in user
    assert "Chỉ trả lời dựa trên" in call["messages"][0]["content"]


def test_accepts_fenced_json_and_comma_markers() -> None:
    raw = "```json\n" + reply("Cả hai [1, 2].", [{"text": "Cả hai", "sources": [1, 2]}]) + "\n```"

    draft = run(FakeModel(raw))

    assert draft.claims[0].citation_ids == ("cit_01", "cit_02")


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        ("không phải json", "malformed_json"),
        ("[1,2]", "malformed_json"),
        (reply("", [{"text": "a", "sources": [1]}]), "empty_answer"),
        (reply("Có [1].", []), "no_claims"),
        (reply("Không có mã.", [{"text": "a", "sources": [1]}]), "missing_inline_citation"),
        (reply("Mã lạ [9].", [{"text": "a", "sources": [1]}]), "unknown_citation"),
        (reply("Có [1].", [{"text": "a", "sources": [7]}]), "unknown_citation"),
        (reply("Có [1].", [{"text": "a", "sources": ["1"]}]), "unknown_citation"),
        (reply("Có [1].", [{"text": "a", "sources": []}]), "uncited_claim"),
        (reply("Có [1].", [{"text": "a"}]), "uncited_claim"),
        (
            reply("Có [1].", [{"text": "Học phí là 1.500.000 đồng", "sources": [1]}]),
            "unsupported_number",
        ),
        (reply("Có [1].", [{"text": "Cần 120 tín chỉ", "sources": [1]}]), "unsupported_number"),
    ],
)
def test_invalid_drafts_raise_typed_error(raw: str, code: str) -> None:
    with pytest.raises(DraftFormatError) as caught:
        run(FakeModel(raw))

    assert caught.value.code == code


def test_model_failure_propagates_for_orchestrator() -> None:
    with pytest.raises(ModelCallError):
        run(FakeModel(error=ModelCallError("hết thời gian")))


def test_only_first_max_sources_are_given_to_model() -> None:
    many = [candidate(f"chk_{n}", f"Điều {n} quy định mức {n}0 điểm.") for n in range(1, 8)]
    model = FakeModel(reply("Có [1].", [{"text": "Mức 10 điểm", "sources": [1]}]))

    draft = run(model, many)

    assert draft.context_chunk_ids == tuple(f"chk_{n}" for n in range(1, 6))
    assert "NGUỒN 6" not in model.calls[0]["messages"][1]["content"]


def test_rejects_empty_sources() -> None:
    generator = Generator(FakeModel(GOOD), model_label="m")

    with pytest.raises(ValueError):
        asyncio.run(generator.generate("Học phí?", []))


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Học phí 1.200.000 đồng", {"1200000"}),
        ("Học phí 1,200,000 đồng", {"1200000"}),
        ("điểm 2,5 và 01 [1]", {"2.5", "1"}),
        ("Quyết định 123/QĐ-HV ngày 05/09/2026", {"123", "5", "9", "2026"}),
    ],
)
def test_number_normalisation(text: str, expected: set[str]) -> None:
    assert extract_numbers(text) == expected


def test_missing_numbers_ignores_citation_markers() -> None:
    assert missing_numbers("Có 120 tín chỉ [1]", [TIN_CHI]) == set()
    assert missing_numbers("Có 130 tín chỉ", [TIN_CHI]) == {"130"}


def test_eval_script_scores_scripted_cases_and_flags_mock() -> None:
    cases = [
        {
            "question": "q",
            "sources": [{"chunk_id": "chk_1", "text": HOC_PHI}],
            "expected_numbers": ["1200000"],
            "mock_reply": json.loads(
                reply(
                    "Học phí 1.200.000 đồng [1].", [{"text": "Học phí 1.200.000", "sources": [1]}]
                )
            ),
        },
        {
            "question": "q",
            "sources": [{"chunk_id": "chk_2", "text": TIN_CHI}],
            "expected_numbers": ["120"],
            "mock_reply": {"answer": "Sai mã [4].", "claims": [{"text": "x", "sources": [4]}]},
        },
    ]

    report = asyncio.run(
        evaluate(ScriptedModel([c["mock_reply"] for c in cases]), cases, model_label="m")
    )

    assert report["cases"] == 2 and report["valid_drafts"] == 1
    assert report["format_errors"] == 1
    assert report["citation_validity"] == 0.5
    assert report["number_accuracy"] == 1.0


def test_eval_main_mock_on_bundled_cases(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--mock"]) == 0

    out = json.loads(capsys.readouterr().out)
    assert out["mode"] == "mock"
    assert out["citation_validity"] == 1.0 and out["number_accuracy"] == 1.0
    assert "chưa chạy trên endpoint thật" in out["note"]
