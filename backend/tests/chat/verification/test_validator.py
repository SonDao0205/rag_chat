"""Validator với mô hình giả: sai phiên bản, số liệu, mâu thuẫn, mã lạ, lỗi, ngưỡng, trích dẫn."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from app.chat.generation import Claim, GeneratorDraft, ModelCallError
from app.chat.verification import Validator
from app.retrieval.types import Candidate, RetrievalResult, Scores

CONTRACT = Path(__file__).resolve().parents[4] / "contracts/chat/internal/validator_result.json"

HOC_PHI = "Mức học phí là 1.200.000 đồng mỗi tín chỉ."
TIN_CHI = "Sinh viên cần tích lũy đủ 120 tín chỉ để xét tốt nghiệp."


def candidate(chunk_id: str, version_id: str, text: str, **extra: Any) -> Candidate:
    values: dict[str, Any] = {
        "chunk_id": chunk_id,
        "version_id": version_id,
        "doc_id": f"doc_{chunk_id}",
        "version": "2026.1",
        "title": f"Tài liệu {chunk_id}",
        "access_role": "student",
        "group_context_enabled": True,
        "doc_context_enabled": True,
        "text": text,
        "page": 12,
        "section": "Điều 15",
        "paragraph": None,
        "effective_date": date(2026, 9, 1),
        "expires_on": date(2027, 8, 31),
        "file_url": f"/uploads/{chunk_id}.pdf",
        "scores": Scores(dense=0.8, bm25=7.0, rrf=0.03, rerank=0.9),
    }
    values.update(extra)
    return Candidate(**values)


def retrieval(*cands: Candidate, version_ids: Sequence[str] | None = None) -> RetrievalResult:
    return RetrievalResult(
        query="q",
        requester_role="student",
        cohort=None,
        version_ids=tuple(version_ids or [c.version_id for c in cands]),
        candidates=tuple(cands),
        top_score=0.9,
        supplemental_round_used=False,
        insufficient_evidence=False,
    )


def draft(*claims: Claim, answer: str = "Học phí 1.200.000 đồng [1] và 120 tín chỉ [2].") -> Any:
    return GeneratorDraft(
        draft_id="draft_1",
        answer_markdown=answer,
        claims=tuple(claims),
        context_chunk_ids=("chk_1", "chk_2"),
        model="m",
        generated_at="2026-12-03T02:10:05Z",
        citation_chunks={"cit_01": "chk_1", "cit_02": "chk_2"},
    )


C1 = Claim("claim_01", "Học phí là 1.200.000 đồng mỗi tín chỉ", ("cit_01",))
C2 = Claim("claim_02", "Cần 120 tín chỉ để tốt nghiệp", ("cit_02",))
CANDS = (candidate("chk_1", "ver_1", HOC_PHI), candidate("chk_2", "ver_2", TIN_CHI))


@dataclass
class Reply:
    content: str


@dataclass
class FakeValidatorModel:
    content: str = ""
    error: Exception | None = None
    delay: float = 0.0
    calls: list[dict[str, Any]] = field(default_factory=list)

    async def complete(
        self,
        role: str,
        messages: Sequence[Mapping[str, str]],
        *,
        response_format: Mapping[str, str] | None = None,
        deadline: float | None = None,
    ) -> Reply:
        self.calls.append({"role": role, "messages": messages, "deadline": deadline})
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.error is not None:
            raise self.error
        return Reply(self.content)


def verdict_json(score: float = 0.95, **issues: str) -> str:
    claims = []
    for claim_id in ("claim_01", "claim_02"):
        issue = issues.get(claim_id, "none")
        claims.append({"claim_id": claim_id, "supported": issue == "none", "issue": issue})
    return json.dumps({"claims": claims, "score": score})


def validate(
    model: FakeValidatorModel,
    d: Any,
    r: RetrievalResult | None = None,
    *,
    threshold: float = 0.8,
    deadline: float | None = None,
    today: date | None = None,
) -> Any:
    validator = Validator(model, threshold=threshold)
    return asyncio.run(
        validator.validate(d, r or retrieval(*CANDS), deadline=deadline, today=today)
    )


def test_accepts_supported_draft_and_builds_citations_from_metadata() -> None:
    model = FakeValidatorModel(verdict_json(0.94))

    result = validate(model, draft(C1, C2))

    assert result.verdict == "accepted" and result.accepted
    assert result.score == 0.94 and result.threshold == 0.8
    payload = result.as_payload()
    assert "reason" not in payload
    assert payload["claims"][0] == {
        "claim_id": "claim_01",
        "supported": True,
        "citation_ids": ["cit_01"],
        "chunk_ids": ["chk_1"],
    }
    first = result.citations[0].as_payload()
    assert first == {
        "citation_id": "cit_01",
        "doc_id": "doc_chk_1",
        "version": "2026.1",
        "chunk_id": "chk_1",
        "title": "Tài liệu chk_1",
        "effective_date": "2026-09-01",
        "expires_on": "2027-08-31",
        "excerpt": HOC_PHI,
        "location": {"page": 12, "section": "Điều 15"},
        "file_url": "/uploads/chk_1.pdf",
    }
    assert [c.citation_id for c in result.citations] == ["cit_01", "cit_02"]
    call = model.calls[0]
    assert call["role"] == "validator"
    assert HOC_PHI in call["messages"][1]["content"]


def test_citation_omits_absent_optional_fields() -> None:
    cands = (candidate("chk_1", "ver_1", HOC_PHI, expires_on=None, file_url=None), CANDS[1])

    result = validate(FakeValidatorModel(verdict_json()), draft(C1, C2), retrieval(*cands))

    payload = result.citations[0].as_payload()
    assert "expires_on" not in payload and "file_url" not in payload


def test_wrong_version_is_rejected_without_calling_model() -> None:
    model = FakeValidatorModel(verdict_json())
    # chk_1 nay thuộc phiên bản đã không còn trong tập hiện hành của lượt truy xuất.
    result = validate(model, draft(C1, C2), retrieval(*CANDS, version_ids=["ver_2"]))

    assert result.verdict == "rejected" and result.reason == "wrong_version"
    assert [c.supported for c in result.claims] == [False, True]
    assert result.claims[0].reason is not None
    assert model.calls == [] and result.citations == ()


def test_expired_cited_version_is_wrong_version() -> None:
    cands = (candidate("chk_1", "ver_1", HOC_PHI, expires_on=date(2026, 10, 1)), CANDS[1])

    result = validate(
        FakeValidatorModel(verdict_json()),
        draft(C1, C2),
        retrieval(*cands),
        today=date(2026, 12, 1),
    )

    assert result.reason == "wrong_version"


def test_cited_chunk_missing_from_retrieval_is_wrong_version() -> None:
    result = validate(FakeValidatorModel(verdict_json()), draft(C1, C2), retrieval(CANDS[1]))

    assert result.reason == "wrong_version"


def test_unsupported_number_in_claim_is_rejected_by_rules() -> None:
    bad = replace(C1, text="Học phí là 1.500.000 đồng mỗi tín chỉ")
    model = FakeValidatorModel(verdict_json())

    result = validate(model, draft(bad, C2))

    assert result.verdict == "rejected" and result.reason == "unsupported_claim"
    assert model.calls == []


def test_unsupported_number_only_in_answer_is_rejected() -> None:
    d = draft(C1, C2, answer="Học phí là 9.999.000 đồng [1] và 120 tín chỉ [2].")

    result = validate(FakeValidatorModel(verdict_json()), d)

    assert result.reason == "unsupported_claim"


def test_unknown_citation_code_is_rejected() -> None:
    odd = replace(C1, citation_ids=("cit_09",))

    result = validate(FakeValidatorModel(verdict_json()), draft(odd, C2))

    assert result.reason == "unsupported_claim"
    assert result.claims[0].chunk_ids == ()


def test_citation_outside_context_is_rejected() -> None:
    d = replace(draft(C1, C2), context_chunk_ids=("chk_2",))

    result = validate(FakeValidatorModel(verdict_json()), d)

    assert result.reason == "unsupported_claim"


def test_model_flags_conflicting_sources() -> None:
    model = FakeValidatorModel(verdict_json(0.4, claim_02="conflicting_sources"))

    result = validate(model, draft(C1, C2))

    assert result.verdict == "rejected" and result.reason == "conflicting_sources"
    assert [c.supported for c in result.claims] == [True, False]
    assert result.score == 0.4


def test_model_flags_missing_evidence_and_unsupported() -> None:
    missing = validate(
        FakeValidatorModel(verdict_json(0.3, claim_01="missing_evidence")), draft(C1, C2)
    )
    unsupported = validate(
        FakeValidatorModel(verdict_json(0.3, claim_01="unsupported_claim")), draft(C1, C2)
    )

    assert missing.reason == "missing_evidence"
    assert unsupported.reason == "unsupported_claim"


def test_unsupported_without_issue_defaults_to_missing_evidence() -> None:
    raw = json.dumps(
        {
            "claims": [
                {"claim_id": "claim_01", "supported": False},
                {"claim_id": "claim_02", "supported": True},
            ],
            "score": 0.5,
        }
    )

    result = validate(FakeValidatorModel(raw), draft(C1, C2))

    assert result.reason == "missing_evidence"


def test_score_below_threshold_is_rejected_even_if_all_claims_supported() -> None:
    result = validate(FakeValidatorModel(verdict_json(0.79)), draft(C1, C2))

    assert result.verdict == "rejected" and result.reason == "missing_evidence"
    assert all(c.supported for c in result.claims)
    assert result.score == 0.79
    assert result.citations == ()


def test_score_equal_to_threshold_is_accepted() -> None:
    result = validate(FakeValidatorModel(verdict_json(0.8)), draft(C1, C2))

    assert result.verdict == "accepted"


@pytest.mark.parametrize(
    "raw",
    [
        "không phải json",
        json.dumps({"claims": [], "score": 0.9}),
        json.dumps({"claims": [{"claim_id": "claim_01", "supported": True}], "score": 0.9}),
        json.dumps({"claims": [], "score": "cao"}),
        json.dumps({"claims": [], "score": 1.7}),
        verdict_json(0.9).replace('"none"', '"la"', 1),
    ],
)
def test_unusable_model_reply_is_validator_unavailable(raw: str) -> None:
    result = validate(FakeValidatorModel(raw), draft(C1, C2))

    assert result.verdict == "error" and result.reason == "validator_unavailable"
    assert result.claims == () and result.score is None and result.citations == ()


def test_model_error_is_validator_unavailable() -> None:
    result = validate(FakeValidatorModel(error=ModelCallError("lỗi mạng")), draft(C1, C2))

    assert result.verdict == "error"
    assert result.as_payload() == {
        "draft_id": "draft_1",
        "verdict": "error",
        "reason": "validator_unavailable",
        "claims": [],
        "score": None,
        "threshold": 0.8,
    }


def test_deadline_exceeded_is_validator_unavailable() -> None:
    slow = FakeValidatorModel(verdict_json(), delay=1.0)

    started = time.monotonic()
    result = validate(slow, draft(C1, C2), deadline=time.monotonic() + 0.05)

    assert result.verdict == "error" and result.reason == "validator_unavailable"
    assert time.monotonic() - started < 0.8


def test_expired_deadline_does_not_call_model() -> None:
    model = FakeValidatorModel(verdict_json())

    result = validate(model, draft(C1, C2), deadline=time.monotonic() - 1)

    assert result.verdict == "error"


def test_rejected_payload_has_no_draft_content_and_matches_contract_keys() -> None:
    bad = replace(C1, text="Học phí là 1.500.000 đồng mỗi tín chỉ")
    result = validate(FakeValidatorModel(verdict_json()), draft(bad, C2))
    examples = {
        e["name"]: e["value"] for e in json.loads(CONTRACT.read_text(encoding="utf-8"))["examples"]
    }

    payload = result.as_payload()

    assert set(payload) == set(examples["rejected_missing_evidence"])
    assert "1.500.000" not in json.dumps(payload, ensure_ascii=False)
    assert set(payload["claims"][0]) == set(examples["rejected_missing_evidence"]["claims"][0])
    accepted = validate(FakeValidatorModel(verdict_json()), draft(C1, C2)).as_payload()
    assert set(accepted) == set(examples["accepted"])
