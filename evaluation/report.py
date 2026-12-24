"""Dựng `report.json` và `report.md`, so từng chỉ số với ngưỡng nghiệm thu."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from evaluation.metrics import MetricValue
from evaluation.thresholds import MOCK_BANNER, THRESHOLD_BY_KEY, THRESHOLDS

NOT_MEASURED = "chưa đo được"
LIMITS = (
    "Ngữ cảnh (contexts) lấy từ `citations[].excerpt` vì API chat không trả các đoạn đã đưa cho "
    "Generator; Context Precision/Recall bị đo thấp hơn thực tế khi mô hình không trích hết.",
    "Token và chi phí là ước lượng ở tầng harness (ký tự/3), không phải usage của nhà cung cấp; "
    "retry nội bộ của HttpModelClient không thấy được.",
    "Độ trễ đo đầu-cuối trong tiến trình qua TestClient, tuần tự; chưa gồm mạng và tải đồng thời.",
    "Backend lọc phiên bản tài liệu theo ngày hiện tại (không nhận ngày giả lập), nên `as_of_date` "
    "của mẫu không được áp dụng.",
)


def _status(key: str, value: float | None) -> dict[str, Any]:
    threshold = THRESHOLD_BY_KEY[key]
    return {
        "key": key,
        "label": threshold.label,
        "value": value,
        "threshold": threshold.limit,
        "op": threshold.op,
        "unit": threshold.unit,
        "proposed": threshold.proposed,
        "status": "chưa đo được"
        if value is None
        else ("đạt" if threshold.passes(value) else "không đạt"),
    }


def gate_values(
    quality: Mapping[str, MetricValue],
    behavior: Mapping[str, Any],
    latency: Mapping[str, Any],
    errors: Mapping[str, Any],
    citation: Mapping[str, Any] | None,
) -> dict[str, float | None]:
    return {
        "faithfulness": quality["faithfulness"].value,
        "answer_relevancy": quality["answer_relevancy"].value,
        "context_precision": quality["context_precision"].value,
        "context_recall": quality["context_recall"].value,
        "citation_accuracy": citation["accuracy"] if citation else None,
        "correct_refusal_rate": behavior["correct_refusal"]["rate"],
        "false_refusal_rate": behavior["false_refusal_rate"],
        "latency_p50_direct_s": latency["direct"]["p50_s"],
        "latency_p95_all_s": latency["all"]["p95_s"],
        "error_rate": errors["error_rate"],
    }


def unmeasured_reasons(
    quality: Mapping[str, MetricValue],
    behavior: Mapping[str, Any],
    latency: Mapping[str, Any],
    citation: Mapping[str, Any] | None,
) -> dict[str, str]:
    reasons = {k: v.reason for k, v in quality.items() if v.value is None and v.reason}
    if citation is None or citation["accuracy"] is None:
        reasons["citation_accuracy"] = (
            "cần rà thủ công: điền cột `correct` trong citation_review.csv rồi chạy "
            "`python -m evaluation.citation_score`"
        )
    if behavior["correct_refusal"]["rate"] is None:
        reasons["correct_refusal_rate"] = "bộ dữ liệu không có mẫu cần từ chối"
    if behavior["false_refusal_rate"] is None:
        reasons["false_refusal_rate"] = "bộ dữ liệu không có mẫu cần trả lời"
    if latency["direct"]["p50_s"] is None:
        reasons["latency_p50_direct_s"] = "không có mẫu direct để đo độ trễ"
    if latency["all"]["p95_s"] is None:
        reasons["latency_p95_all_s"] = "không có lượt đo độ trễ"
    return reasons


def build_report(
    *,
    meta: Mapping[str, Any],
    dataset: Mapping[str, Any],
    behavior: Mapping[str, Any],
    quality: Mapping[str, MetricValue],
    latency: Mapping[str, Any],
    errors: Mapping[str, Any],
    cost: Mapping[str, Any],
    environment: Mapping[str, Any],
    citation: Mapping[str, Any] | None,
    citation_review: Mapping[str, Any],
) -> dict[str, Any]:
    values = gate_values(quality, behavior, latency, errors, citation)
    gates = [_status(t.key, values[t.key]) for t in THRESHOLDS]
    mock = bool(meta["mock"])
    return {
        "meta": dict(meta),
        "banner": MOCK_BANNER if mock else None,
        "dataset": dict(dataset),
        "gates": gates,
        "gates_passed": all(g["status"] == "đạt" for g in gates),
        "quality": {k: v.to_dict() for k, v in quality.items()},
        "behavior": dict(behavior),
        "latency": dict(latency),
        "errors": dict(errors),
        "cost": dict(cost),
        "citation_review": dict(citation_review),
        "unmeasured": unmeasured_reasons(quality, behavior, latency, citation),
        "limits": list(LIMITS),
        "environment": dict(environment),
    }


def write_json(path: Path, report: Mapping[str, Any]) -> None:
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _fmt(value: float | None, unit: str = "", pct: bool = False) -> str:
    if value is None:
        return NOT_MEASURED
    if pct:
        return f"{value:.1%}"
    return f"{value:.3f}{(' ' + unit) if unit else ''}"


def _pct_or_na(value: float | None) -> str:
    return NOT_MEASURED if value is None else f"{value:.1%}"


def _gate_row(gate: Mapping[str, Any]) -> str:
    ratio_like = gate["unit"] == ""
    value = gate["value"]
    shown = _fmt(value, gate["unit"], pct=ratio_like and gate["key"] in PERCENT_KEYS)
    limit = gate["threshold"]
    limit_text = (
        f"{limit:.0%}" if gate["key"] in PERCENT_KEYS else f"{limit:g} {gate['unit']}".strip()
    )
    mark = {"đạt": "đạt", "không đạt": "KHÔNG ĐẠT"}.get(gate["status"], NOT_MEASURED)
    note = " (đề xuất)" if gate["proposed"] else ""
    return f"| {gate['label']} | {shown} | {gate['op']} {limit_text}{note} | {mark} |"


PERCENT_KEYS = {"citation_accuracy", "correct_refusal_rate", "false_refusal_rate", "error_rate"}


def render_markdown(report: Mapping[str, Any]) -> str:
    meta = report["meta"]
    lines: list[str] = [f"# Báo cáo đánh giá — {meta['label']}", ""]
    if report["banner"]:
        lines += [f"> **{report['banner']}**", ""]
    ds = report["dataset"]
    lines += [
        f"- Thời điểm (UTC): {meta['started_at']}",
        f"- Chế độ: {meta['mode']}; split: {meta['split']}; seed: {meta['seed']}",
        f"- Dataset: `{ds['dataset_version']}` (test_frozen: {ds['test_frozen']}); "
        f"{ds['counts']['total']} mẫu",
        f"- Ragas: {meta['ragas_version']}; judge: {meta['judge']}",
        f"- Kết luận nghiệm thu: {'ĐẠT' if report['gates_passed'] else 'CHƯA ĐẠT hoặc chưa đo đủ'}",
        "",
        "## So với ngưỡng nghiệm thu",
        "",
        "| Chỉ số | Giá trị | Ngưỡng | Kết quả |",
        "| --- | --- | --- | --- |",
        *[_gate_row(g) for g in report["gates"]],
        "",
    ]
    if report["unmeasured"]:
        lines += ["### Chưa đo được", ""]
        lines += [f"- `{key}`: {reason}" for key, reason in report["unmeasured"].items()]
        lines.append("")

    lines += [
        "## Chất lượng (Ragas)",
        "",
        "| Chỉ số | Giá trị | Đã chấm | Mẫu số |",
        "| --- | --- | --- | --- |",
    ]
    for key, item in report["quality"].items():
        lines.append(
            f"| {key} | {_fmt(item['value'])} | {item['n_scored']}/{item['n_total']} | "
            f"{item['denominator']} |"
        )
    lines.append("")

    b = report["behavior"]
    need = b["need_answer"]
    cr = b["correct_refusal"]
    cl = b["clarify"]
    lines += [
        "## Hành vi",
        "",
        f"- Cần trả lời: {b['need_answer_total']} mẫu → trả lời {need['answered']}, "
        f"từ chối {need['refused']}, hỏi làm rõ {need['clarification_required']}, "
        f"lỗi kỹ thuật {need['technical_error']}",
        f"- Độ bao phủ trả lời: {_pct_or_na(b['answer_coverage'])}",
        f"- Từ chối nhầm: {_pct_or_na(b['false_refusal_rate'])}",
        f"- Từ chối đúng: {_pct_or_na(cr['rate'])} ({cr['refused']}/{cr['expected_refuse']}; "
        f"trả lời thay vì từ chối {cr['answered_instead']}, lỗi {cr['technical_error']})",
        f"- Hỏi làm rõ đúng: {_pct_or_na(cl['rate'])} "
        f"({cl['asked_first']}/{cl['expected_clarify']}; "
        f"trả lời sau bổ sung {cl['answered_after']}, "
        f"trả lời không hỏi {cl['answered_without_asking']})",
        "",
    ]

    lat = report["latency"]
    lines += [
        "## Độ trễ và lỗi",
        "",
        f"- Số lượt đo (`--latency-runs`): {lat['runs']}",
        f"- direct: p50 {_fmt(lat['direct']['p50_s'], 's')}, "
        f"p95 {_fmt(lat['direct']['p95_s'], 's')} (n={lat['direct']['n']})",
        f"- toàn bộ: p50 {_fmt(lat['all']['p50_s'], 's')}, "
        f"p95 {_fmt(lat['all']['p95_s'], 's')} (n={lat['all']['n']})",
        f"- Lỗi kỹ thuật: {report['errors']['technical_errors']}/"
        f"{report['errors']['requests']} request "
        f"({_pct_or_na(report['errors']['error_rate'])}), tính sau retry/fallback của backend",
        "",
    ]

    cost = report["cost"]
    lines += [
        "## Token và chi phí (ước lượng)",
        "",
        f"Đơn giá: {cost['pricing_note']}",
        "",
        "| Vai trò | Lượt gọi | Dự phòng | Lỗi | Token vào | Token ra | Chi phí |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for role, item in cost["roles"].items():
        lines.append(
            f"| {role} | {item['calls']} | {item['fallback_calls']} | {item['failed_calls']} | "
            f"{item['input_tokens']} | {item['output_tokens']} | "
            f"{item['cost']} {cost['currency']} |"
        )
    total = cost["total"]
    lines += [
        f"| **Tổng** | | | | {total['input_tokens']} | {total['output_tokens']} | "
        f"{total['cost']} {cost['currency']} |",
        "",
    ]

    review = report["citation_review"]
    lines += [
        "## Rà soát trích dẫn thủ công",
        "",
        f"- Tệp: `{review['file']}` ({review['rows']} dòng, {review['samples']} mẫu, "
        f"seed {meta['seed']})",
        "- Điền cột `correct` bằng `đúng`/`sai`, rồi chạy "
        f"`python -m evaluation.citation_score {review['file']}`.",
        "",
        "## Môi trường",
        "",
        "```json",
        json.dumps(report["environment"], ensure_ascii=False, indent=2),
        "```",
        "",
        "## Giới hạn của phép đo",
        "",
        *[f"- {text}" for text in report["limits"]],
        "",
    ]
    return "\n".join(lines)


def write_markdown(path: Path, report: Mapping[str, Any]) -> None:
    path.write_text(render_markdown(report), encoding="utf-8")
