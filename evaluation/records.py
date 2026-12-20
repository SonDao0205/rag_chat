"""Kiểu bản ghi kết quả một mẫu. Không chứa khóa API; câu hỏi chỉ nằm trong tệp kết quả cục bộ."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

ANSWERED = "answered"
REFUSED = "refused"
CLARIFICATION = "clarification_required"
ERROR = "error"
STATUSES = (ANSWERED, REFUSED, CLARIFICATION, ERROR)


@dataclass(frozen=True, slots=True)
class Turn:
    """Một lần gọi `POST /chat`."""

    seconds: float
    status: str
    http_status: int
    error_code: str | None = None
    used_clarification: bool = False


@dataclass(slots=True)
class Outcome:
    """Kết quả cuối của một mẫu sau tối đa hai lượt (hỏi, rồi bổ sung nếu được hỏi làm rõ)."""

    sample_id: str
    category: str
    expected_behavior: str
    first_status: str
    final_status: str
    answer: str = ""
    citations: list[dict[str, Any]] = field(default_factory=list)
    contexts: list[str] = field(default_factory=list)
    turns: list[Turn] = field(default_factory=list)

    @property
    def total_seconds(self) -> float:
        return sum(t.seconds for t in self.turns)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
