"""Ngưỡng nghiệm thu theo docs/REQUIREMENTS.md §5."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

type Op = Literal[">=", "<=", "<"]

# Mã thoát của `python -m evaluation.run`.
EXIT_OK = 0
EXIT_FAILED = 1
EXIT_USAGE = 2  # thiếu biến môi trường, dữ liệu hoặc tham số sai
EXIT_NOT_FROZEN = 3  # từ chối chạy test set chưa đóng băng

MOCK_BANNER = "mock, không phải số đo chất lượng"


@dataclass(frozen=True, slots=True)
class Threshold:
    key: str
    label: str
    limit: float
    op: Op
    unit: str = ""
    proposed: bool = False  # mốc còn là đề xuất cần chốt

    def passes(self, value: float) -> bool:
        if self.op == ">=":
            return value >= self.limit
        if self.op == "<=":
            return value <= self.limit
        return value < self.limit


THRESHOLDS: tuple[Threshold, ...] = (
    Threshold("faithfulness", "Faithfulness", 0.85, ">="),
    Threshold("answer_relevancy", "Answer Relevancy", 0.80, ">="),
    Threshold("context_precision", "Context Precision", 0.75, ">="),
    Threshold("context_recall", "Context Recall", 0.75, ">="),
    Threshold("citation_accuracy", "Trích dẫn đúng", 0.95, ">=", proposed=True),
    Threshold("correct_refusal_rate", "Từ chối đúng", 0.90, ">="),
    Threshold("false_refusal_rate", "Từ chối nhầm", 0.10, "<", proposed=True),
    Threshold("latency_p50_direct_s", "Độ trễ p50 (nhóm direct)", 4.5, "<=", "giây"),
    Threshold("latency_p95_all_s", "Độ trễ p95 (toàn bộ)", 10.0, "<=", "giây"),
    Threshold("error_rate", "Tỷ lệ lỗi kỹ thuật", 0.01, "<"),
)

THRESHOLD_BY_KEY = {item.key: item for item in THRESHOLDS}
