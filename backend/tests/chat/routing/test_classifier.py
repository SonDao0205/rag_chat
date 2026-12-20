"""Test phân loại bằng quy tắc và nhận diện khóa."""

from __future__ import annotations

import pytest

from app.chat.routing import Classification, classify, extract_cohort, extract_cohorts


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Điều kiện tốt nghiệp khóa 2022", ["K2022"]),
        ("điều kiện tốt nghiệp K2022", ["K2022"]),
        ("khoá 2023 học phí bao nhiêu", ["K2023"]),
        ("so sánh khóa 2021 và k 2022", ["K2021", "K2022"]),
        ("khóa 2022 và khóa 2022", ["K2022"]),
        ("tốt nghiệp khóa 22", []),
        ("Quyết định 123/QĐ-HV", []),
        ("năm 2022 có gì", []),
        ("Kiểm tra 20221 người", []),
    ],
)
def test_extract_cohorts(text: str, expected: list[str]) -> None:
    assert extract_cohorts(text) == expected


def test_extract_cohort_first_or_none() -> None:
    assert extract_cohort("so sánh K2021 và K2022") == "K2021"
    assert extract_cohort("không có") is None


@pytest.mark.parametrize(
    "question",
    [
        "Quyết định 123/QĐ-HV nói gì về học phí?",
        "Nội dung Thông tư 08/2021/TT-BGDĐT",
        "Điều kiện tốt nghiệp theo quyết định 1234/QĐ-PTIT",
    ],
)
def test_document_number_is_direct_even_without_cohort(question: str) -> None:
    assert classify(question) is Classification.DIRECT


@pytest.mark.parametrize(
    "question",
    [
        "So sánh điều kiện tốt nghiệp khóa 2021 và khóa 2022",
        "Điều kiện tốt nghiệp khóa 2022 và chuẩn ngoại ngữ đầu ra là gì?",
        "Em vừa muốn bảo lưu vừa muốn chuyển ngành thì làm sao?",
        "Thủ tục xin bảo lưu thế nào? Thời hạn tối đa bao lâu?",
    ],
)
def test_multi_intent(question: str) -> None:
    assert classify(question, profile_cohort="K2022") is Classification.MULTI_INTENT


@pytest.mark.parametrize(
    "question",
    [
        "Điều kiện tốt nghiệp là gì?",
        "Học phí một tín chỉ bao nhiêu?",
        "Chuẩn ngoại ngữ đầu ra thế nào?",
    ],
)
def test_missing_cohort_is_ambiguous(question: str) -> None:
    assert classify(question) is Classification.AMBIGUOUS


def test_profile_cohort_resolves_ambiguity() -> None:
    assert classify("Điều kiện tốt nghiệp là gì?", profile_cohort="K2022") is Classification.DIRECT


def test_cohort_in_question_resolves_ambiguity() -> None:
    assert classify("Điều kiện tốt nghiệp khóa 2022 là gì?") is Classification.DIRECT


@pytest.mark.parametrize(
    "question",
    [
        "Lịch thi của tôi tuần sau là khi nào?",
        "Điểm của em môn giải tích là bao nhiêu?",
        "Hôm nay thời tiết thế nào?",
        "Viết code Python giúp em",
    ],
)
def test_out_of_scope(question: str) -> None:
    assert classify(question, profile_cohort="K2022") is Classification.OUT_OF_SCOPE


def test_unsure_defaults_to_direct() -> None:
    assert classify("Thư viện mở cửa mấy giờ?") is Classification.DIRECT
