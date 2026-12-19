"""Test ghép phần bổ sung và chọn khóa."""

from __future__ import annotations

from app.chat.clarification import merge_supplement, resolve_cohort


def test_merge_joins_original_and_supplement() -> None:
    assert (
        merge_supplement("Điều kiện tốt nghiệp?", "khóa 2022") == "Điều kiện tốt nghiệp?\nkhóa 2022"
    )


def test_merge_ignores_blank_supplement() -> None:
    assert merge_supplement(" Học phí? ", "  ") == "Học phí?"


def test_supplement_cohort_beats_profile() -> None:
    assert resolve_cohort("mình khóa 2023", "K2022") == ("K2023", "question")


def test_profile_used_when_supplement_has_no_cohort() -> None:
    assert resolve_cohort("không rõ", "K2022") == ("K2022", "profile")


def test_no_cohort_anywhere() -> None:
    assert resolve_cohort("không rõ", None) == (None, "none")
