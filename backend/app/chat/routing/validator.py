"""Plan Validator: kiểm tra kế hoạch của Planner trước khi truy xuất.

Kiểm cấu trúc, số truy vấn con (1–4), độ liên quan với câu hỏi gốc, phạm vi khóa và
loại truy vấn trùng. Kế hoạch hợp lệ trả về danh sách `SubQuery` đã đánh lại mã q1..qn.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import Any

from app.chat.routing.cohort import extract_cohorts
from app.chat.routing.types import Scope, SubQuery
from app.indexing.tokenizer import tokenize

MAX_QUERIES = 4
MAX_QUERY_LENGTH = 300

_STOPWORDS = frozenset(
    "là và của có cho các một những được không thì này đó khi nào gì sao bao nhiêu "
    "như thế với trong về từ để hay hoặc cũng đã sẽ em tôi mình bạn".split()
)


@dataclass(frozen=True, slots=True)
class ValidationResult:
    queries: list[SubQuery]
    problems: list[str]

    @property
    def valid(self) -> bool:
        return not self.problems


def _content_tokens(text: str) -> set[str]:
    return {t for t in tokenize(text) if t not in _STOPWORDS and not t.isdigit()}


def _normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).lower().split())


def validate_plan(raw: Any, *, question: str, scope: Scope) -> ValidationResult:
    """Kiểm một kế hoạch thô (đã `json.loads`) so với câu hỏi gốc và phạm vi."""
    if not isinstance(raw, dict) or not isinstance(raw.get("queries"), list):
        return ValidationResult([], ["Thiếu danh sách queries."])
    allowed = set(extract_cohorts(question))
    if scope.cohort:
        allowed.add(scope.cohort)
    question_tokens = _content_tokens(question)

    problems: list[str] = []
    accepted: list[SubQuery] = []
    seen: set[str] = set()
    for index, item in enumerate(raw["queries"], start=1):
        if not isinstance(item, dict):
            problems.append(f"Truy vấn {index} không phải đối tượng.")
            continue
        text = item.get("text")
        intent = item.get("intent")
        declared = item.get("cohort")
        if not isinstance(text, str) or not text.strip():
            problems.append(f"Truy vấn {index} thiếu text.")
            continue
        if not isinstance(intent, str) or not intent.strip():
            problems.append(f"Truy vấn {index} thiếu intent.")
            continue
        if declared is not None and not isinstance(declared, str):
            problems.append(f"Truy vấn {index} có cohort sai kiểu.")
            continue
        text = " ".join(text.split())
        if len(text) > MAX_QUERY_LENGTH:
            problems.append(f"Truy vấn {index} quá dài.")
            continue
        cohorts = set(extract_cohorts(text))
        if declared:
            cohorts.add(declared.strip().upper())
        if allowed and not cohorts <= allowed:
            problems.append(f"Truy vấn {index} ngoài phạm vi khóa.")
            continue
        if not (_content_tokens(text) & question_tokens):
            problems.append(f"Truy vấn {index} không liên quan câu hỏi.")
            continue
        key = _normalize(text)
        if key in seen:
            continue
        seen.add(key)
        cohort = declared.strip().upper() if declared else scope.cohort
        accepted.append(SubQuery("", text, intent.strip(), cohort))

    if not accepted and not problems:
        problems.append("Kế hoạch không có truy vấn nào.")
    if len(accepted) > MAX_QUERIES:
        problems.append(f"Kế hoạch có hơn {MAX_QUERIES} truy vấn con.")
    if problems:
        return ValidationResult([], problems)
    numbered = [
        SubQuery(f"q{i}", query.text, query.intent, query.cohort)
        for i, query in enumerate(accepted, start=1)
    ]
    return ValidationResult(numbered, [])
