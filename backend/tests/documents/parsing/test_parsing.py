"""Test P2-B: kiểm tra tệp, trích xuất, chia chunk, ổn định định danh."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest

from app.documents.parsing import (
    MAX_UPLOAD_BYTES,
    ChunkConfig,
    ChunkMeta,
    ParseError,
    extract_document,
    looks_like_personal_list,
    parse_and_chunk,
    version_id_for,
)

FIXTURES = Path(__file__).resolve().parents[4] / "fixtures" / "documents"
CATALOG = json.loads((FIXTURES / "catalog.json").read_text(encoding="utf-8"))
META = ChunkMeta(
    doc_id="doc_x",
    version="2026.1",
    group_id="grp_x",
    access_role="student",
    effective_date="2026-09-01",
)


def _chunks(name: str, meta: ChunkMeta = META) -> list:
    return parse_and_chunk(FIXTURES / "files" / name, name, meta)


def test_every_catalog_file_parses_and_has_contract_fields() -> None:
    for entry in CATALOG["documents"]:
        name = Path(entry["file"]).name
        chunks = _chunks(name)
        assert chunks, name
        for chunk in chunks:
            payload = chunk.as_payload()
            assert payload["version_id"] == version_id_for("doc_x", "2026.1")
            assert payload["chunk_id"].startswith("chk_")
            assert payload["text"].strip()
            assert payload["token_count"] == len(payload["text"].split())
            assert payload["access_role"] == "student"
        assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
        assert len({c.chunk_id for c in chunks}) == len(chunks)


def test_reingest_same_content_gives_same_ids() -> None:
    first = _chunks("quy-che-dao-tao-mau-2026.1.txt")
    second = _chunks("quy-che-dao-tao-mau-2026.1.txt")
    assert [c.chunk_id for c in first] == [c.chunk_id for c in second]
    other = _chunks("quy-che-dao-tao-mau-2025.1.txt")
    assert not {c.chunk_id for c in first} & {c.chunk_id for c in other}


def test_tuition_table_split_by_row_with_header_unit_and_note() -> None:
    chunks = [c for c in _chunks("hoc-phi-mau-2026-2027.txt") if c.table]
    expected = next(d for d in CATALOG["documents"] if d["doc_id"] == "doc_hoc_phi")["expected"]
    assert len(chunks) == len(expected["table_rows"])
    for chunk, row in zip(chunks, expected["table_rows"], strict=True):
        assert chunk.table is not None
        assert chunk.table["row"]["Ngành"] == row["program"]
        assert chunk.table["row"]["Khóa"] == row["cohort"]
        assert chunk.table["numbers"]["Học phí"] == row["price_per_credit"]
        assert expected["unit"] in chunk.text
        assert "Bảng 1" in chunk.text
        assert "Ghi chú" in chunk.text
        assert chunk.location.section == "Bảng 1"


def test_docx_table_rows_match_expected_numbers() -> None:
    chunks = [c for c in _chunks("quy-che-hoc-bong-mau.docx") if c.table]
    expected = next(d for d in CATALOG["documents"] if d["doc_id"] == "doc_hoc_bong")["expected"]
    amounts = [next(iter(c.table["numbers"].values())) for c in chunks if c.table]
    assert amounts == [row["amount"] for row in expected["table_rows"]]


def test_article_location_and_document_numbers_preserved() -> None:
    chunks = _chunks("quy-che-dao-tao-mau-2026.1.txt")
    graduation = next(c for c in chunks if "145 tín chỉ" in c.text)
    assert graduation.location.section == "Chương I, Điều 2"
    assert any("456/QĐ-HV" in c.text for c in chunks)
    assert any("123/QĐ-HV" in c.text for c in chunks)


def test_pdf_pages_are_tracked() -> None:
    chunks = _chunks("thu-tuc-cap-bang-diem-mau.pdf")
    assert {c.location.page for c in chunks} == {1, 2}
    assert any("30.000" in c.text and c.location.page == 2 for c in chunks)


def test_long_text_respects_size_and_overlap(tmp_path: Path) -> None:
    sentences = [f"Câu số {i} nói về quy định áp dụng cho sinh viên khóa 2022." for i in range(60)]
    path = tmp_path / "dai.txt"
    path.write_text("Điều 1. Dài\n" + " ".join(sentences), encoding="utf-8")
    cfg = ChunkConfig(max_chars=500, min_overlap=100, max_overlap=150)
    chunks = parse_and_chunk(path, "dai.txt", META, config=cfg)
    assert len(chunks) > 3
    assert all(len(c.text) <= 500 for c in chunks)
    for prev, cur in zip(chunks, chunks[1:], strict=False):
        tail = prev.text[-150:]
        assert any(piece in tail for piece in cur.text.split(". ")[:1]), "thiếu chồng lắp"


def test_unicode_is_normalized_nfc(tmp_path: Path) -> None:
    import unicodedata

    path = tmp_path / "u.txt"
    path.write_text(unicodedata.normalize("NFD", "Điều 1. Học phí\u200b  12.000"), encoding="utf-8")
    text = parse_and_chunk(path, "u.txt", META)[0].text
    assert unicodedata.is_normalized("NFC", text)
    assert "\u200b" not in text and "  " not in text and "12.000" in text


@pytest.mark.parametrize(
    ("name", "media", "content", "code"),
    [
        ("a.exe", None, b"MZ", "unsupported_media_type"),
        ("a.pdf", "text/plain", b"%PDF-1.4", "unsupported_media_type"),
        ("a.pdf", None, b"not a pdf", "unsupported_media_type"),
        ("a.txt", None, b"%PDF-1.4 fake", "unsupported_media_type"),
        ("a.txt", None, b"PK\x03\x04zip", "unsupported_media_type"),
        ("a.docx", None, b"plain text", "unsupported_media_type"),
        ("a.txt", None, b"", "invalid_input"),
        ("a.txt", None, b"\xff\xfe\xfa invalid utf8 \x80", "invalid_input"),
        ("a.pdf", None, b"%PDF-1.4\ngarbage", "invalid_input"),
        ("a.docx", None, b"PK\x03\x04garbage", "invalid_input"),
    ],
)
def test_bad_files_rejected_with_contract_code(
    tmp_path: Path, name: str, media: str | None, content: bytes, code: str
) -> None:
    path = tmp_path / name
    path.write_bytes(content)
    with pytest.raises(ParseError) as caught:
        extract_document(path, name, media)
    assert caught.value.code == code


def test_oversize_file_rejected_before_parsing(tmp_path: Path) -> None:
    path = tmp_path / "big.txt"
    with path.open("wb") as handle:
        handle.truncate(MAX_UPLOAD_BYTES + 1)
    with pytest.raises(ParseError) as caught:
        extract_document(path, "big.txt", "text/plain")
    assert caught.value.code == "file_too_large"
    assert caught.value.http_status == 413


def test_exactly_30mb_is_accepted_by_size_check(tmp_path: Path) -> None:
    path = tmp_path / "ok.txt"
    path.write_bytes(b"a" * MAX_UPLOAD_BYTES)
    assert extract_document(path, "ok.txt", "text/plain").blocks


def test_pdf_without_text_layer_rejected(tmp_path: Path) -> None:
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(595, 842)
    path = tmp_path / "scan.pdf"
    with path.open("wb") as handle:
        writer.write(handle)
    with pytest.raises(ParseError) as caught:
        extract_document(path, "scan.pdf", "application/pdf")
    assert caught.value.code == "invalid_input"


def test_docx_zip_bomb_rejected(tmp_path: Path) -> None:
    path = tmp_path / "bomb.docx"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", "<w:document/>")
        archive.writestr("word/junk.bin", b"\0" * (50 * 1024 * 1024))
    with pytest.raises(ParseError) as caught:
        extract_document(path, "bomb.docx")
    assert caught.value.code == "invalid_input"


def test_negative_fixture_flagged_as_personal_list_and_catalog_not() -> None:
    negative = (FIXTURES / "negative" / "danh-sach-ca-nhan-gia-lap.txt").read_text("utf-8")
    assert looks_like_personal_list(negative)
    for entry in CATALOG["documents"]:
        text = (FIXTURES / entry["file"]).read_bytes().decode("utf-8", errors="ignore")
        assert not looks_like_personal_list(text), entry["file"]
