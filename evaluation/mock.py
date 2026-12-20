"""Mô hình giả tất định cho chế độ `--mock`: chạy được không cần khóa, không gọi mạng.

Mô phỏng ba vai Planner, Generator, Validator bằng quy tắc. Generator chọn câu trong nguồn
trùng token nhiều nhất với câu hỏi và trích đúng nguyên văn nên qua được kiểm tra số liệu của
backend. Kết quả chỉ kiểm chứng đường ống, không đo được chất lượng mô hình.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence

from app.indexing.tokenizer import tokenize
from app.models import ChatMessage, ModelReply, ModelRole, ResponseFormat

_SOURCE = re.compile(r"<<<NGUỒN (\d+) \|.*?>>>\n(.*?)\n<<<HẾT NGUỒN", re.S)
_QUESTION = re.compile(r"CÂU HỎI:\n(.*?)\n\n<<<NGUỒN", re.S)
_CLAIM_ID = re.compile(r"claim_\d+")
_SENTENCE_SPLIT = re.compile(r"(?<=[.;])\s+|\n+")
MAX_CITED = 2
MAX_SENTENCE_CHARS = 300


def _best_sentence(text: str, wanted: set[str]) -> tuple[int, str]:
    best = (-1, "")
    for part in _SENTENCE_SPLIT.split(text):
        sentence = part.strip().rstrip(".;")
        if not sentence or len(sentence) > MAX_SENTENCE_CHARS:
            continue
        overlap = len(wanted & set(tokenize(sentence)))
        if overlap > best[0]:
            best = (overlap, sentence)
    return best


class MockModel:
    """`ModelClient` giả. `fallback_every` > 0 đánh dấu mỗi lần gọi thứ N là dùng model dự phòng."""

    def __init__(self, label: str = "mock-model") -> None:
        self._label = label

    async def complete(
        self,
        role: ModelRole,
        messages: Sequence[ChatMessage],
        *,
        response_format: ResponseFormat | None = None,
        deadline: float | None = None,
        request_id: str | None = None,
    ) -> ModelReply:
        role = ModelRole(role)
        if role is ModelRole.PLANNER:
            body = self._plan(messages[-1].content)
        elif role is ModelRole.GENERATOR:
            body = self._draft(messages[-1].content)
        else:
            body = self._verdict(messages[-1].content)
        return ModelReply(json.dumps(body, ensure_ascii=False), self._label, role)

    @staticmethod
    def _plan(prompt: str) -> dict[str, object]:
        question = prompt.split("Câu hỏi:", 1)[-1].split("\nKế hoạch trước", 1)[0].strip()
        return {"queries": [{"text": question, "intent": "tong_hop", "cohort": None}]}

    @staticmethod
    def _draft(prompt: str) -> dict[str, object]:
        found = _QUESTION.search(prompt)
        wanted = set(tokenize(found.group(1))) if found else set()
        scored: list[tuple[int, int, str]] = []
        for number, text in _SOURCE.findall(prompt):
            overlap, sentence = _best_sentence(text, wanted)
            if sentence:
                scored.append((overlap, int(number), sentence))
        picked = sorted(
            sorted(scored, key=lambda item: (-item[0], item[1]))[:MAX_CITED], key=lambda i: i[1]
        )
        if not picked:
            return {"answer": "Không có căn cứ.", "claims": []}
        answer = " ".join(f"{sentence} [{number}]." for _, number, sentence in picked)
        claims = [{"text": sentence, "sources": [number]} for _, number, sentence in picked]
        return {"answer": answer, "claims": claims}

    @staticmethod
    def _verdict(prompt: str) -> dict[str, object]:
        ids = list(dict.fromkeys(_CLAIM_ID.findall(prompt)))
        claims = [{"claim_id": cid, "supported": True, "issue": "none"} for cid in ids]
        return {"claims": claims, "score": 0.95}
