from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def write(path: Path, rows: list[dict]) -> None:
    path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"
    )


def run(check, data_dir: Path) -> list[str]:
    return check.validate(data_dir, ROOT)


def mutate(data_dir: Path, name: str, fn) -> None:
    rows = read(data_dir / name)
    fn(rows)
    write(data_dir / name, rows)


def first(rows: list[dict], behavior: str) -> dict:
    return next(r for r in rows if r["expected_behavior"] == behavior)


def test_real_dataset_is_valid(check, data_dir):
    assert run(check, data_dir) == []


def test_missing_field_is_reported(check, data_dir):
    mutate(data_dir, "dev.jsonl", lambda rows: rows[0].pop("persona"))
    assert any("thiếu trường persona" in e for e in run(check, data_dir))


def test_behavior_must_match_category(check, data_dir):
    mutate(data_dir, "dev.jsonl", lambda rows: rows[0].update(expected_behavior="refuse"))
    assert any("phải có expected_behavior=answer" in e for e in run(check, data_dir))


def test_refuse_with_context_rejected(check, data_dir):
    def edit(rows):
        answer = first(rows, "answer")
        refuse = first(rows, "refuse")
        refuse["reference_contexts"] = answer["reference_contexts"]

    mutate(data_dir, "test.jsonl", edit)
    assert any("reference_contexts rỗng" in e for e in run(check, data_dir))


def test_context_text_must_be_in_source(check, data_dir):
    def edit(rows):
        first(rows, "answer")["reference_contexts"][0]["text"] = "Câu này không có trong nguồn."

    mutate(data_dir, "test.jsonl", edit)
    assert any("không là chuỗi con" in e for e in run(check, data_dir))


def test_context_whitespace_is_normalized(check, data_dir):
    def edit(rows):
        ctx = first(rows, "answer")["reference_contexts"][0]
        ctx["text"] = ctx["text"].replace(" ", "  \n ", 1)

    mutate(data_dir, "test.jsonl", edit)
    assert run(check, data_dir) == []


def test_context_doc_must_be_in_manifest(check, data_dir):
    def edit(rows):
        first(rows, "answer")["reference_contexts"][0]["doc_id"] = "doc_khong_co"

    mutate(data_dir, "test.jsonl", edit)
    assert any("không có trong manifest" in e for e in run(check, data_dir))


def test_duplicate_sample_id(check, data_dir):
    mutate(data_dir, "dev.jsonl", lambda rows: rows[1].update(sample_id=rows[0]["sample_id"]))
    assert any("sample_id trùng" in e for e in run(check, data_dir))


def test_duplicate_question_within_set(check, data_dir):
    mutate(data_dir, "test.jsonl", lambda rows: rows[1].update(question=rows[0]["question"] + "?"))
    assert any("câu hỏi trùng" in e for e in run(check, data_dir))


def test_near_duplicate_between_dev_and_test(check, data_dir):
    dev = read(data_dir / "dev.jsonl")

    def edit(rows):
        rows[0]["question"] = dev[0]["question"].replace("?", " nhỉ?")

    mutate(data_dir, "test.jsonl", edit)
    assert any("gần trùng dev/test" in e for e in run(check, data_dir))


def test_category_ratio_out_of_tolerance(check, data_dir):
    def edit(rows):
        for row in rows:
            if row["category"] == "ambiguous":
                row.update(category="direct", expected_behavior="answer")

    mutate(data_dir, "test.jsonl", edit)
    errors = run(check, data_dir)
    assert any("tỷ lệ ambiguous" in e for e in errors)


def test_student_cannot_have_answer_from_lecturer_doc(check, data_dir):
    def edit(rows):
        row = next(
            r
            for r in rows
            if r["persona"]["role"] == "lecturer" and r["expected_behavior"] == "answer"
        )
        row["persona"]["role"] = "student"

    mutate(data_dir, "test.jsonl", edit)
    assert any("không đủ quyền đọc" in e for e in run(check, data_dir))


def test_jaccard_and_normalisation(check):
    assert check.jaccard("A b c", "a  B c") == 1.0
    assert check.jaccard("a b", "c d") == 0.0
    assert check.question_key("Học phí?  ") == check.question_key("học phí")


def test_freeze_then_verify_then_drift(check, data_dir):
    assert check.main(["--data-dir", str(data_dir), "--root", str(ROOT), "--freeze"]) == 0
    version = json.loads((data_dir / "VERSION.json").read_text(encoding="utf-8"))
    assert version["test_frozen"] is True and version["frozen"] is True
    assert version["dev_frozen"] is False
    assert version["frozen_at"] == dt.date.today().isoformat()
    assert run(check, data_dir) == []
    # dev chưa đóng băng: sửa dev được phép
    mutate(data_dir, "dev.jsonl", lambda rows: rows[0].update(notes="đã sửa"))
    assert run(check, data_dir) == []
    # test đã đóng băng: sửa là lỗi
    mutate(data_dir, "test.jsonl", lambda rows: rows[0].update(notes="đã sửa"))
    assert any("test.jsonl: sha256 lệch" in e for e in run(check, data_dir))
    assert check.main(["--data-dir", str(data_dir), "--root", str(ROOT)]) == 1


def test_refreeze_after_drift_needs_new_version(check, data_dir):
    args = ["--data-dir", str(data_dir), "--root", str(ROOT)]
    assert check.main([*args, "--freeze"]) == 0
    mutate(data_dir, "test.jsonl", lambda rows: rows[0].update(notes="đã sửa"))
    assert check.main([*args, "--freeze"]) == 1
    assert check.main([*args, "--freeze", "--dataset-version", "1.0.1"]) == 0
    assert check.main(args) == 0


def test_freeze_all_sets_both_flags(check, data_dir):
    assert check.main(["--data-dir", str(data_dir), "--root", str(ROOT), "--freeze", "all"]) == 0
    version = json.loads((data_dir / "VERSION.json").read_text(encoding="utf-8"))
    assert version["dev_frozen"] and version["test_frozen"]


def test_corpus_hash_drift_in_manifest(check, data_dir):
    manifest_path = data_dir / "corpus_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["documents"][0]["sha256"] = "0" * 64
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    assert any("sha256 lệch với" in e for e in run(check, data_dir))


def test_required_scenarios_present(check):
    """Dữ liệu thật phải có đủ ca quyền, hiệu lực, khóa."""
    rows = read(ROOT / "evaluation" / "data" / "test.jsonl")
    refused_student = [
        r for r in rows if r["expected_behavior"] == "refuse" and r["persona"]["role"] == "student"
    ]
    answered_lecturer = [
        r
        for r in rows
        if r["expected_behavior"] == "answer" and r["persona"]["role"] in ("lecturer", "admin")
    ]
    clarify = [r for r in rows if r["expected_behavior"] == "clarify"]
    assert refused_student and answered_lecturer
    assert clarify and all(r["persona"]["cohort"] is None for r in clarify)
    assert len({r["as_of_date"] for r in rows}) > 3
