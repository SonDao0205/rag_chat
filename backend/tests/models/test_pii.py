"""Test bộ che PII."""

from __future__ import annotations

import pytest

from app.models import mask_pii

PII_SAMPLES = [
    ("Email của tôi là nguyen.van.a@stu.ptit.edu.vn nhé", "nguyen.van.a@stu.ptit.edu.vn"),
    ("liên hệ b21dccn001@stu.ptit.edu.vn", "b21dccn001@stu.ptit.edu.vn"),
    ("Số điện thoại 0912345678 của em", "0912345678"),
    ("gọi 0912 345 678 giúp em", "0912 345 678"),
    ("gọi 091-234-5678 giúp em", "091-234-5678"),
    ("gọi 091.234.5678 giúp em", "091.234.5678"),
    ("số +84912345678 ạ", "+84912345678"),
    ("số +84 912 345 678 ạ", "+84 912 345 678"),
    ("điện thoại bàn 02438354567", "02438354567"),
    ("CCCD của em là 001203004567", "001203004567"),
    ("căn cước 079203001234", "079203001234"),
    ("Mã sinh viên B21DCCN001 hỏi về học phí", "B21DCCN001"),
    ("em là n20dcat045 khóa 2020", "n20dcat045"),
    ("MSV: B19DCPT123.", "B19DCPT123"),
    ("hai email a@x.vn và b@y.com", "a@x.vn"),
    ("sđt 0987654321, email c@d.vn", "0987654321"),
    ("sinh viên B22DCVT199 và B22DCVT200", "B22DCVT199"),
    ("CCCD 038099001234 và sđt 0338123456", "038099001234"),
    ("0861234567 là số của em", "0861234567"),
    ("email: le.thi_b+tag@ptit.edu.vn", "le.thi_b+tag@ptit.edu.vn"),
]


@pytest.mark.parametrize(("text", "secret"), PII_SAMPLES)
def test_pii_masked(text: str, secret: str) -> None:
    assert secret not in mask_pii(text)


def test_pii_recall_at_least_95_percent() -> None:
    caught = sum(secret not in mask_pii(text) for text, secret in PII_SAMPLES)
    assert caught / len(PII_SAMPLES) >= 0.95


@pytest.mark.parametrize(
    "text",
    [
        "Quyết định 123/QĐ-HV về học phí",
        "Theo Thông tư 08/2021/TT-BGDĐT",
        "Điều 5 khoản 2 của quy chế đào tạo",
        "Điều kiện tốt nghiệp khóa 2022",
        "Học phí 12.500.000 đồng mỗi kỳ",
        "Quyết định số 1234/QĐ-PTIT ngày 12/05/2024",
    ],
)
def test_document_numbers_and_normal_text_unchanged(text: str) -> None:
    assert mask_pii(text) == text


def test_mask_tokens_keep_sentence() -> None:
    masked = mask_pii("Em B21DCCN001 (0912345678) hỏi học phí")
    assert masked == "Em [MÃ_SV] ([SĐT]) hỏi học phí"
