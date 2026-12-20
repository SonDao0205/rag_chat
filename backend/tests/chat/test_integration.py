"""Chuỗi thật Planner, Retriever, Generator, Validator và điều phối; chỉ thay mô hình, chỉ mục."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.accounts.passwords import BcryptPasswordHasher
from app.chat.backends import (
    ClarificationAdapter,
    GeneratorAdapter,
    ModelBridge,
    PlannerAdapter,
    RetrieverAdapter,
    ValidatorAdapter,
)
from app.chat.clarification import ClarificationService
from app.chat.db import DbRunner
from app.chat.generation import Generator
from app.chat.orchestrator import ChatOrchestrator
from app.chat.source_access import CatalogSourceAccess
from app.chat.throttle import ChatRateLimiter
from app.chat.verification import Validator
from app.main import create_app
from app.models import ChatMessage, ModelReply, ModelRole, ResponseFormat
from app.retrieval import LexicalFakeReranker, Retriever
from tests.chat.conftest import PASSWORD, USERS
from tests.chat.fakes import FakePii
from tests.conftest import make_settings
from tests.retrieval.conftest import Corpus
from tests.w2_db import seed_account

HOC_PHI = "Mức học phí là 1.200.000 đồng mỗi tín chỉ."
TOT_NGHIEP = "Điều kiện tốt nghiệp cần tích lũy đủ 120 tín chỉ."
GIANG_VIEN = "Mức thù lao giảng viên thỉnh giảng là 300.000 đồng mỗi giờ."
QUESTION = "Học phí và thù lao và điều kiện tốt nghiệp là gì?"


class ScriptedModels:
    """ModelClient giả theo vai trò; bản nháp trích dẫn đúng những nguồn chứa từ khóa."""

    def __init__(self, keywords: Sequence[str]) -> None:
        self.keywords = keywords
        self.sources_seen: list[str] = []

    async def complete(
        self,
        role: ModelRole,
        messages: Sequence[ChatMessage],
        *,
        response_format: ResponseFormat | None = None,
        deadline: float | None = None,
        request_id: str | None = None,
    ) -> ModelReply:
        body: dict[str, object]
        if role is ModelRole.PLANNER:
            body = {"queries": [{"text": QUESTION, "intent": "tong_hop", "cohort": None}]}
        elif role is ModelRole.GENERATOR:
            body = self._draft(messages[-1].content)
        else:
            claims = re.findall(r"claim_\d+", messages[-1].content)
            body = {
                "claims": [
                    {"claim_id": c, "supported": True, "issue": "none"}
                    for c in dict.fromkeys(claims)
                ],
                "score": 0.95,
            }
        return ModelReply(json.dumps(body, ensure_ascii=False), "fake", role)

    def _draft(self, prompt: str) -> dict[str, object]:
        blocks = re.findall(r"<<<NGUỒN (\d+) \|.*?>>>\n(.*?)\n<<<HẾT NGUỒN", prompt, re.S)
        self.sources_seen = [text for _, text in blocks]
        picked = [
            (int(number), text)
            for number, text in blocks
            if any(word in text for word in self.keywords)
        ]
        if not picked:
            return {"answer": "Không có căn cứ.", "claims": []}
        answer = " ".join(f"{text.rstrip('.')} [{number}]." for number, text in picked)
        claims = [{"text": text.rstrip("."), "sources": [number]} for number, text in picked]
        return {"answer": answer, "claims": claims}


@dataclass
class Rig:
    client: TestClient
    models: ScriptedModels
    corpus: Corpus
    headers: dict[str, dict[str, str]]

    def ask(self, who: str = "student", question: str = QUESTION) -> dict[str, object]:
        response = self.client.post(
            "/chat", json={"question": question, "session_id": None}, headers=self.headers[who]
        )
        assert response.status_code == 200, response.text
        return response.json()  # type: ignore[no-any-return]


@pytest.fixture
def rig(schema_dsn: str, tmp_path: Path) -> Iterator[Rig]:
    with psycopg.connect(schema_dsn, autocommit=True) as seed:
        hashed = BcryptPasswordHasher(rounds=4).hash(PASSWORD)
        for user_id, email, role, cohort in USERS.values():
            seed_account(
                seed,
                user_id=user_id,
                email=email,
                role=role,
                cohort=cohort,
                is_change_pass=True,
                password_hash=hashed,
            )
    settings = make_settings(
        tmp_path,
        database_url=schema_dsn,
        auth_jwt_secret="k" * 40,
        chat_rate_limit_per_minute=1000,
        chat_daily_quota=1000,
        chat_deadline_seconds=10.0,
    )
    models = ScriptedModels(["học phí", "thù lao", "tốt nghiệp"])
    corpus_connection = psycopg.connect(schema_dsn, autocommit=True)
    corpus = Corpus(corpus_connection, tmp_path / "chroma-chat")
    corpus.document("hp", access_role="student")
    corpus.version("hp", "1", [HOC_PHI], file_path=None)
    corpus.document("tn", access_role="student")
    corpus.version("tn", "1", [TOT_NGHIEP], file_path=None)
    corpus.document("gv", access_role="lecturer")
    corpus.version("gv", "1", [GIANG_VIEN], file_path=None)
    dense, bm25 = corpus.index_all()
    with TestClient(create_app(settings)) as client:
        app = client.app
        db = DbRunner(app.state.db_pool, app.state.thread_pool)  # type: ignore[attr-defined]
        bridge = ModelBridge(models)
        app.state.chat_service = ChatOrchestrator(  # type: ignore[attr-defined]
            planner=PlannerAdapter(models),
            retriever=RetrieverAdapter(Retriever(dense, bm25, LexicalFakeReranker(), tau1=0.0), db),
            generator=GeneratorAdapter(Generator(bridge, model_label="fake")),
            validator=ValidatorAdapter(Validator(bridge, threshold=0.8)),
            clarifications=ClarificationAdapter(ClarificationService(ttl_minutes=30), db),
            pii=FakePii(),
            source_access=CatalogSourceAccess(),
            db=db,
            rate_limiter=ChatRateLimiter(per_minute=1000),
            deadline_seconds=10.0,
            daily_quota=1000,
            retention_days=90,
        )
        headers: dict[str, dict[str, str]] = {}
        for name, (_, email, _, _) in USERS.items():
            login = client.post("/auth/login", json={"email": email, "password": PASSWORD})
            assert login.status_code == 200, login.text
            headers[name] = {"Authorization": f"Bearer {login.json()['access_token']}"}
        try:
            yield Rig(client, models, corpus, headers)
        finally:
            corpus_connection.close()


def cited_text(body: dict[str, object], answer_number: int) -> str:
    """Nội dung đoạn mà giao diện mở ra khi người dùng bấm [n] trong câu trả lời."""
    citations = body["citations"]
    assert isinstance(citations, list)
    return str(citations[answer_number - 1]["excerpt"])


def test_inline_markers_point_at_the_same_source_in_citation_list(rig: Rig) -> None:
    body = rig.ask("student")

    assert body["status"] == "answered", body
    answer = str(body["answer"])
    markers = [int(n) for n in re.findall(r"\[(\d+)\]", answer)]
    citations = body["citations"]
    assert isinstance(citations, list) and len(citations) == len(markers) == 2
    for number in markers:
        sentence = next(s for s in answer.split(". ") if f"[{number}]" in s)
        assert cited_text(body, number).rstrip(".") in sentence


def test_markers_stay_contiguous_when_generator_skips_a_source(rig: Rig) -> None:
    rig.models.keywords = ["tốt nghiệp"]

    body = rig.ask("student")

    assert body["status"] == "answered", body
    assert re.findall(r"\[(\d+)\]", str(body["answer"])) == ["1"]
    assert len(body["citations"]) == 1  # type: ignore[arg-type]
    assert "tốt nghiệp" in cited_text(body, 1)


def test_lecturer_only_document_reaches_lecturer_but_never_student(rig: Rig) -> None:
    student = rig.ask("student")
    assert all(GIANG_VIEN not in text for text in rig.models.sources_seen)
    assert "thù lao" not in json.dumps(student, ensure_ascii=False)

    lecturer = rig.ask("lecturer", QUESTION + " khóa 2022")
    assert any(GIANG_VIEN in text for text in rig.models.sources_seen)
    assert "thù lao" in " ".join(cited_text(lecturer, n) for n in (1, 2, 3))


def test_disabled_document_is_not_retrieved(rig: Rig) -> None:
    rig.corpus.connection.execute("UPDATE documents SET context_enabled = false WHERE doc_id='hp'")

    body = rig.ask("student")

    assert all(HOC_PHI not in text for text in rig.models.sources_seen)
    assert "học phí" not in json.dumps(body, ensure_ascii=False).lower()


def test_session_of_another_user_is_not_readable(rig: Rig) -> None:
    session_id = rig.ask("student")["session_id"]

    other = rig.client.get(f"/chat/sessions/{session_id}", headers=rig.headers["other"])
    owner = rig.client.get(f"/chat/sessions/{session_id}", headers=rig.headers["student"])

    assert other.status_code == 404
    assert owner.status_code == 200
