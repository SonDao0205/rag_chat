"""Test Plan Validator."""

from __future__ import annotations

from typing import Any

from app.chat.routing import Scope, validate_plan

QUESTION = "Điều kiện tốt nghiệp và chuẩn ngoại ngữ đầu ra khóa 2022"
SCOPE = Scope("K2022", "question", "student", "student")


def plan_of(*texts: str, cohort: str | None = "K2022") -> dict[str, Any]:
    return {"queries": [{"text": t, "intent": "i", "cohort": cohort} for t in texts]}


def test_valid_plan_gets_sequential_ids() -> None:
    result = validate_plan(
        plan_of("Điều kiện tốt nghiệp khóa 2022", "Chuẩn ngoại ngữ đầu ra khóa 2022"),
        question=QUESTION,
        scope=SCOPE,
    )
    assert result.valid
    assert [q.query_id for q in result.queries] == ["q1", "q2"]
    assert result.queries[0].cohort == "K2022"


def test_duplicates_are_removed_not_rejected() -> None:
    result = validate_plan(
        plan_of("Điều kiện tốt nghiệp", "  điều kiện   tốt nghiệp ", "Chuẩn ngoại ngữ"),
        question=QUESTION,
        scope=SCOPE,
    )
    assert result.valid
    assert [q.text for q in result.queries] == ["Điều kiện tốt nghiệp", "Chuẩn ngoại ngữ"]


def test_zero_queries_invalid() -> None:
    assert not validate_plan({"queries": []}, question=QUESTION, scope=SCOPE).valid


def test_five_distinct_queries_invalid() -> None:
    texts = [f"Điều kiện tốt nghiệp mục {n}" for n in "abcde"]
    result = validate_plan(plan_of(*texts), question=QUESTION, scope=SCOPE)
    assert not result.valid


def test_four_queries_valid() -> None:
    texts = [f"Điều kiện tốt nghiệp mục {n}" for n in "abcd"]
    assert validate_plan(plan_of(*texts), question=QUESTION, scope=SCOPE).valid


def test_irrelevant_query_invalid() -> None:
    result = validate_plan(plan_of("Thời tiết Hà Nội hôm nay"), question=QUESTION, scope=SCOPE)
    assert not result.valid


def test_other_cohort_in_text_is_out_of_scope() -> None:
    result = validate_plan(
        plan_of("Điều kiện tốt nghiệp khóa 2019", cohort=None), question=QUESTION, scope=SCOPE
    )
    assert not result.valid


def test_other_cohort_in_field_is_out_of_scope() -> None:
    result = validate_plan(
        plan_of("Điều kiện tốt nghiệp", cohort="K2019"), question=QUESTION, scope=SCOPE
    )
    assert not result.valid


def test_comparison_question_allows_every_cohort_it_names() -> None:
    question = "So sánh điều kiện tốt nghiệp khóa 2021 và khóa 2022"
    plan = {
        "queries": [
            {"text": "Điều kiện tốt nghiệp khóa 2021", "intent": "a", "cohort": "K2021"},
            {"text": "Điều kiện tốt nghiệp khóa 2022", "intent": "a", "cohort": "K2022"},
        ]
    }
    assert validate_plan(plan, question=question, scope=SCOPE).valid


def test_structure_errors() -> None:
    for raw in (None, [], {}, {"queries": "x"}, {"queries": ["x"]}):
        assert not validate_plan(raw, question=QUESTION, scope=SCOPE).valid
    bad_items = [
        {"intent": "i"},
        {"text": "Điều kiện tốt nghiệp"},
        {"text": "", "intent": "i"},
        {"text": "Điều kiện tốt nghiệp", "intent": "i", "cohort": 5},
        {"text": "Điều kiện tốt nghiệp " + "x" * 400, "intent": "i"},
    ]
    for item in bad_items:
        assert not validate_plan({"queries": [item]}, question=QUESTION, scope=SCOPE).valid


def test_scope_without_cohort_does_not_restrict() -> None:
    scope = Scope(None, "none", "student", "student")
    result = validate_plan(
        plan_of("Điều kiện tốt nghiệp khóa 2019", cohort=None),
        question="Điều kiện tốt nghiệp và chuẩn ngoại ngữ",
        scope=scope,
    )
    assert result.valid
