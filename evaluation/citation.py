"""Rà soát trích dẫn thủ công: xuất CSV 30 mẫu cố định theo seed, và tính tỷ lệ khẳng định đúng.

CSV có một dòng cho mỗi cặp (khẳng định chính, trích dẫn) của mẫu được chọn. Người rà điền cột
`correct` bằng "đúng" hoặc "sai". Dòng bỏ trống bị bỏ qua và báo riêng.
"""

from __future__ import annotations

import csv
import random
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from evaluation.dataset import Sample
from evaluation.records import ANSWERED, Outcome

REVIEW_SIZE = 30
COLUMNS = (
    "sample_id",
    "main_claim",
    "citation_no",
    "chunk_id",
    "document",
    "location",
    "excerpt",
    "correct",
)
CORRECT = {"đúng", "dung", "true", "1", "yes", "y", "đ"}
WRONG = {"sai", "false", "0", "no", "n", "s"}
_MARKER = re.compile(r"\[(\d+)\]")
_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")


def pick_samples(outcomes: Mapping[str, Outcome], seed: int, size: int = REVIEW_SIZE) -> list[str]:
    """Chọn tối đa `size` mẫu có trích dẫn, tất định theo seed (không phụ thuộc thứ tự dict)."""
    eligible = sorted(
        sid for sid, o in outcomes.items() if o.final_status == ANSWERED and o.citations
    )
    return sorted(random.Random(seed).sample(eligible, min(size, len(eligible))))


def claim_for(answer: str, number: int) -> str:
    """Câu chính trong câu trả lời mang dấu [number]; nếu không thấy, trả cả câu trả lời."""
    for sentence in _SENTENCE.split(answer):
        if number in {int(n) for n in _MARKER.findall(sentence)}:
            return _strip_markers(sentence)
    return _strip_markers(answer)


def _strip_markers(text: str) -> str:
    """Bỏ dấu [n] và khoảng trắng thừa trước dấu câu."""
    return re.sub(r"\s+([.,;:!?])", r"\1", _MARKER.sub("", text)).strip()


def _location(citation: Mapping[str, Any]) -> str:
    loc = citation.get("location") or {}
    parts = []
    if loc.get("page") is not None:
        parts.append(f"trang {loc['page']}")
    if loc.get("section"):
        parts.append(str(loc["section"]))
    return ", ".join(parts)


def review_rows(outcomes: Mapping[str, Outcome], seed: int) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for sample_id in pick_samples(outcomes, seed):
        outcome = outcomes[sample_id]
        for number, citation in enumerate(outcome.citations, start=1):
            rows.append(
                {
                    "sample_id": sample_id,
                    "main_claim": claim_for(outcome.answer, number),
                    "citation_no": str(number),
                    "chunk_id": str(citation.get("chunk_id", "")),
                    "document": f"{citation.get('title', '')} ({citation.get('doc_id', '')} "
                    f"v{citation.get('version', '')})",
                    "location": _location(citation),
                    "excerpt": str(citation.get("excerpt", "")),
                    "correct": "",
                }
            )
    return rows


def write_review(path: Path, outcomes: Mapping[str, Outcome], seed: int) -> int:
    """Ghi CSV (UTF-8 có BOM để Excel đọc đúng tiếng Việt). Trả số dòng."""
    rows = review_rows(outcomes, seed)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def score_review(path: Path) -> dict[str, Any]:
    """Tỷ lệ khẳng định đúng = số dòng "đúng" / số dòng đã chấm (đúng + sai)."""
    right = wrong = blank = invalid = 0
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None or "correct" not in reader.fieldnames:
            raise ValueError("CSV thiếu cột `correct`")
        for row in reader:
            value = (row.get("correct") or "").strip().lower()
            if not value:
                blank += 1
            elif value in CORRECT:
                right += 1
            elif value in WRONG:
                wrong += 1
            else:
                invalid += 1
    graded = right + wrong
    return {
        "rows": right + wrong + blank + invalid,
        "graded": graded,
        "correct": right,
        "wrong": wrong,
        "blank": blank,
        "invalid": invalid,
        "accuracy": right / graded if graded else None,
        "complete": blank == 0 and invalid == 0 and graded > 0,
    }


def review_samples_note(samples: Sequence[Sample]) -> str:
    return f"{REVIEW_SIZE} mẫu answered có trích dẫn, chọn theo seed cố định từ {len(samples)} mẫu"
