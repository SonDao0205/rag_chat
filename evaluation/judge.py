"""Chấm bốn chỉ số Ragas: judge giả tất định (mock) và judge Ragas thật.

Giao diện `Judge.score` nhận các mẫu cần chấm và trả điểm theo (chỉ số, sample_id). Lỗi của
judge ở một mẫu cho điểm None chứ không làm hỏng cả lượt chạy.
"""

from __future__ import annotations

import hashlib
import logging
import warnings
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from evaluation.metrics import (
    METRIC_FAITHFULNESS,
    METRIC_PRECISION,
    METRIC_RECALL,
    METRIC_RELEVANCY,
    RAGAS_METRICS,
)

logger = logging.getLogger(__name__)

type Scores = dict[str, dict[str, float | None]]

# Khoảng điểm của judge giả: đủ rải để thấy báo cáo hoạt động, không gắn với chất lượng thật.
FAKE_RANGES: dict[str, tuple[float, float]] = {
    METRIC_FAITHFULNESS: (0.80, 1.00),
    METRIC_RELEVANCY: (0.75, 0.98),
    METRIC_PRECISION: (0.70, 0.95),
    METRIC_RECALL: (0.70, 0.95),
}


@dataclass(frozen=True, slots=True)
class JudgeItem:
    sample_id: str
    question: str
    answer: str
    contexts: tuple[str, ...]
    reference_answer: str
    reference_contexts: tuple[str, ...]


class Judge(Protocol):
    name: str
    is_mock: bool

    def score(self, items_by_metric: Mapping[str, Sequence[JudgeItem]]) -> Scores: ...


def _unit(sample_id: str, metric: str) -> float:
    digest = hashlib.sha256(f"{metric}:{sample_id}".encode()).digest()
    return int.from_bytes(digest[:8], "big") / 2**64


class FakeJudge:
    """Điểm tất định từ băm (chỉ số, sample_id). Không phản ánh chất lượng."""

    name = "fake-judge"
    is_mock = True

    def score(self, items_by_metric: Mapping[str, Sequence[JudgeItem]]) -> Scores:
        result: Scores = {}
        for metric, items in items_by_metric.items():
            low, high = FAKE_RANGES[metric]
            result[metric] = {
                item.sample_id: round(low + (high - low) * _unit(item.sample_id, metric), 4)
                for item in items
            }
        return result


class RagasJudge:
    """Judge Ragas 0.4.x qua endpoint tương thích OpenAI cấu hình bằng `EVAL_JUDGE_*`."""

    is_mock = False

    def __init__(self, settings: Mapping[str, str]) -> None:
        self._settings = dict(settings)
        self.name = f"ragas:{settings['EVAL_JUDGE_MODEL']}"

    def _build(self) -> tuple[Any, Any, dict[str, Any]]:
        from langchain_openai import ChatOpenAI, OpenAIEmbeddings
        from ragas.embeddings import LangchainEmbeddingsWrapper
        from ragas.llms import LangchainLLMWrapper

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            from ragas.metrics import (
                Faithfulness,
                LLMContextPrecisionWithReference,
                LLMContextRecall,
                ResponseRelevancy,
            )
        base = self._settings["EVAL_JUDGE_BASE_URL"]
        key = self._settings["EVAL_JUDGE_API_KEY"]
        llm = LangchainLLMWrapper(
            ChatOpenAI(
                model=self._settings["EVAL_JUDGE_MODEL"], base_url=base, api_key=key, temperature=0
            )
        )
        embeddings = LangchainEmbeddingsWrapper(
            OpenAIEmbeddings(
                model=self._settings["EVAL_JUDGE_EMBEDDING_MODEL"],
                base_url=base,
                api_key=key,
                check_embedding_ctx_length=False,
            )
        )
        metrics = {
            METRIC_FAITHFULNESS: Faithfulness(),
            METRIC_RELEVANCY: ResponseRelevancy(),
            METRIC_PRECISION: LLMContextPrecisionWithReference(),
            METRIC_RECALL: LLMContextRecall(),
        }
        return llm, embeddings, metrics

    def score(self, items_by_metric: Mapping[str, Sequence[JudgeItem]]) -> Scores:
        from ragas import EvaluationDataset, SingleTurnSample, evaluate
        from ragas.run_config import RunConfig

        llm, embeddings, metrics = self._build()
        result: Scores = {}
        for metric in RAGAS_METRICS:
            items = list(items_by_metric.get(metric, ()))
            result[metric] = {}
            if not items:
                continue
            dataset = EvaluationDataset(
                [
                    SingleTurnSample(
                        user_input=item.question,
                        response=item.answer,
                        retrieved_contexts=list(item.contexts),
                        reference=item.reference_answer,
                        reference_contexts=list(item.reference_contexts),
                    )
                    for item in items
                ]
            )
            try:
                frame = evaluate(
                    dataset,
                    metrics=[metrics[metric]],
                    llm=llm,
                    embeddings=embeddings,
                    run_config=RunConfig(timeout=120, max_retries=3, max_workers=4),
                    show_progress=False,
                    raise_exceptions=False,
                ).to_pandas()
            except Exception as error:
                logger.warning("Judge lỗi ở chỉ số %s: %s", metric, type(error).__name__)
                result[metric] = {item.sample_id: None for item in items}
                continue
            column = metrics[metric].name
            for item, value in zip(items, frame[column].tolist(), strict=True):
                number = float(value)
                result[metric][item.sample_id] = None if number != number else number
        return result


def build_items(samples: Sequence[Any], outcomes: Mapping[str, Any]) -> dict[str, list[JudgeItem]]:
    """Gom mẫu cho từng chỉ số theo mẫu số của `evaluation.metrics`."""
    from evaluation.metrics import answer_metric_scope, context_metric_scope

    by_id = {s.sample_id: s for s in samples}
    answer_ids = answer_metric_scope(samples, dict(outcomes))
    context_ids = context_metric_scope(samples, dict(outcomes))

    def item(sample_id: str) -> JudgeItem:
        sample = by_id[sample_id]
        outcome = outcomes[sample_id]
        return JudgeItem(
            sample_id=sample_id,
            question=sample.question,
            answer=outcome.answer,
            contexts=tuple(outcome.contexts),
            reference_answer=sample.reference_answer,
            reference_contexts=tuple(c.text for c in sample.reference_contexts),
        )

    return {
        METRIC_FAITHFULNESS: [item(i) for i in answer_ids if outcomes[i].contexts],
        METRIC_RELEVANCY: [item(i) for i in answer_ids],
        METRIC_PRECISION: [item(i) for i in context_ids],
        METRIC_RECALL: [item(i) for i in context_ids],
    }
