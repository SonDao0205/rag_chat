"""Kiểm tra tập dữ liệu đánh giá (chỉ stdlib).

Dùng: python evaluation/dataset_tools/check.py [--freeze [test|dev|all]] [--data-dir DIR]

- Không cờ: kiểm schema, tỷ lệ, tham chiếu nguồn, ranh giới dev/test, băm đã đóng băng.
- `--freeze`: kiểm tra rồi ghi `VERSION.json` (mặc định đóng băng `test`; `dev`, `all` tùy chọn).
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from textutil import file_text, normalize_ws  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "evaluation" / "data"

CATEGORIES = ("direct", "synthesis", "out_of_scope", "ambiguous")
BEHAVIORS = ("answer", "refuse", "clarify")
BEHAVIOR_OF = {
    "direct": "answer",
    "synthesis": "answer",
    "out_of_scope": "refuse",
    "ambiguous": "clarify",
}
ROLES = ("student", "lecturer", "admin")
TARGET_RATIO = {"direct": 40, "synthesis": 30, "out_of_scope": 20, "ambiguous": 10}
RATIO_TOLERANCE = 5.0
SIZE_RANGE = {"dev": (30, 50), "test": (80, 100)}
JACCARD_LIMIT = 0.8
COHORT_RE = re.compile(r"^K\d{4}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SAMPLE_KEYS = (
    "sample_id",
    "question",
    "category",
    "expected_behavior",
    "persona",
    "as_of_date",
    "reference_answer",
    "reference_contexts",
    "expected_citation_doc_ids",
    "notes",
)
CONTEXT_KEYS = ("doc_id", "version", "locator", "text")
MANIFEST_KEYS = (
    "doc_id",
    "version",
    "file",
    "access_role",
    "cohorts",
    "effective_date",
    "expires_on",
    "group",
    "context_enabled",
    "sha256",
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _is_date(value: object) -> bool:
    if not isinstance(value, str) or not DATE_RE.match(value):
        return False
    try:
        dt.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def tokens(text: str) -> set[str]:
    return set(re.findall(r"\w+", normalize_ws(text).lower()))


def jaccard(a: str, b: str) -> float:
    ta, tb = tokens(a), tokens(b)
    if not ta and not tb:
        return 1.0
    return len(ta & tb) / len(ta | tb)


def question_key(text: str) -> str:
    return " ".join(re.findall(r"\w+", normalize_ws(text).lower()))


def load_jsonl(path: Path, errors: list[str]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not path.exists():
        errors.append(f"{path.name}: thiếu tệp")
        return rows
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            errors.append(f"{path.name}:{number}: dòng trống")
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"{path.name}:{number}: JSON không hợp lệ ({exc.msg})")
            continue
        if not isinstance(value, dict):
            errors.append(f"{path.name}:{number}: mỗi dòng phải là một đối tượng JSON")
            continue
        value["__line__"] = number
        rows.append(value)
    return rows


def load_manifest(data_dir: Path, errors: list[str]) -> dict[tuple[str, str], dict[str, Any]]:
    path = data_dir / "corpus_manifest.json"
    if not path.exists():
        errors.append("corpus_manifest.json: thiếu tệp")
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        errors.append(f"corpus_manifest.json: JSON không hợp lệ ({exc.msg})")
        return {}
    documents = raw.get("documents") if isinstance(raw, dict) else None
    if not isinstance(documents, list):
        errors.append("corpus_manifest.json: thiếu danh sách `documents`")
        return {}
    result: dict[tuple[str, str], dict[str, Any]] = {}
    for index, doc in enumerate(documents):
        where = f"corpus_manifest.json[{index}]"
        if not isinstance(doc, dict):
            errors.append(f"{where}: phải là đối tượng")
            continue
        missing = [key for key in MANIFEST_KEYS if key not in doc]
        if missing:
            errors.append(f"{where}: thiếu trường {', '.join(missing)}")
            continue
        if doc["access_role"] not in ROLES:
            errors.append(f"{where}: access_role không hợp lệ")
        if not _is_date(doc["effective_date"]) or (
            doc["expires_on"] is not None and not _is_date(doc["expires_on"])
        ):
            errors.append(f"{where}: ngày hiệu lực không hợp lệ")
        if not isinstance(doc["cohorts"], list) or not all(
            isinstance(c, str) and COHORT_RE.match(c) for c in doc["cohorts"]
        ):
            errors.append(f"{where}: cohorts phải là danh sách mã khóa dạng K2021")
        if not isinstance(doc["context_enabled"], bool):
            errors.append(f"{where}: context_enabled phải là bool")
        key = (doc["doc_id"], doc["version"])
        if key in result:
            errors.append(f"{where}: trùng doc_id/version {key[0]}/{key[1]}")
        result[key] = doc
    return result


def check_manifest_files(
    manifest: dict[tuple[str, str], dict[str, Any]], root: Path, errors: list[str]
) -> dict[str, str]:
    """Kiểm tệp và băm trong manifest; trả văn bản chuẩn hóa theo đường dẫn tệp."""
    texts: dict[str, str] = {}
    for (doc_id, version), doc in manifest.items():
        path = root / doc["file"]
        if not path.is_file():
            errors.append(f"manifest {doc_id}/{version}: không thấy tệp {doc['file']}")
            continue
        if sha256_file(path) != doc["sha256"]:
            errors.append(f"manifest {doc_id}/{version}: sha256 lệch với {doc['file']}")
        try:
            texts[doc["file"]] = file_text(path)
        except (ValueError, OSError, KeyError) as exc:
            errors.append(f"manifest {doc_id}/{version}: không đọc được {doc['file']} ({exc})")
    return texts


def check_sample(
    name: str,
    row: dict[str, Any],
    manifest: dict[tuple[str, str], dict[str, Any]],
    texts: dict[str, str],
    errors: list[str],
) -> None:
    where = f"{name}:{row.get('__line__', '?')}"
    missing = [key for key in SAMPLE_KEYS if key not in row]
    if missing:
        errors.append(f"{where}: thiếu trường {', '.join(missing)}")
        return
    extra = [key for key in row if key not in SAMPLE_KEYS and key != "__line__"]
    if extra:
        errors.append(f"{where}: trường lạ {', '.join(extra)}")
    prefix = name.split(".")[0]
    sid = row["sample_id"]
    if not isinstance(sid, str) or not re.fullmatch(rf"{prefix}-\d{{3}}", sid):
        errors.append(f"{where}: sample_id phải có dạng {prefix}-NNN")
    if not isinstance(row["question"], str) or not row["question"].strip():
        errors.append(f"{where}: question rỗng")
    category = row["category"]
    behavior = row["expected_behavior"]
    if category not in CATEGORIES:
        errors.append(f"{where}: category không hợp lệ")
    if behavior not in BEHAVIORS:
        errors.append(f"{where}: expected_behavior không hợp lệ")
    elif category in BEHAVIOR_OF and BEHAVIOR_OF[category] != behavior:
        errors.append(f"{where}: {category} phải có expected_behavior={BEHAVIOR_OF[category]}")
    persona = row["persona"]
    if not isinstance(persona, dict) or set(persona) != {"role", "cohort"}:
        errors.append(f"{where}: persona phải có đúng role và cohort")
    else:
        if persona["role"] not in ROLES:
            errors.append(f"{where}: persona.role không hợp lệ")
        cohort = persona["cohort"]
        if cohort is not None and not (isinstance(cohort, str) and COHORT_RE.match(cohort)):
            errors.append(f"{where}: persona.cohort phải là null hoặc dạng K2021")
    if not _is_date(row["as_of_date"]):
        errors.append(f"{where}: as_of_date phải là YYYY-MM-DD hợp lệ")
    if not isinstance(row["notes"], str):
        errors.append(f"{where}: notes phải là chuỗi")
    answer = row["reference_answer"]
    contexts = row["reference_contexts"]
    citations = row["expected_citation_doc_ids"]
    if answer is not None and (not isinstance(answer, str) or not answer.strip()):
        errors.append(f"{where}: reference_answer phải là chuỗi không rỗng hoặc null")
    if not isinstance(contexts, list):
        errors.append(f"{where}: reference_contexts phải là danh sách")
        return
    if not isinstance(citations, list) or not all(isinstance(c, str) for c in citations):
        errors.append(f"{where}: expected_citation_doc_ids phải là danh sách chuỗi")
        return
    if behavior == "answer":
        if answer is None:
            errors.append(f"{where}: mẫu answer thiếu reference_answer")
        if not contexts:
            errors.append(f"{where}: mẫu answer thiếu reference_contexts")
    elif behavior in ("refuse", "clarify"):
        if contexts:
            errors.append(f"{where}: mẫu {behavior} phải có reference_contexts rỗng")
        if citations:
            errors.append(f"{where}: mẫu {behavior} phải có expected_citation_doc_ids rỗng")
        if answer is not None:
            errors.append(f"{where}: mẫu {behavior} phải có reference_answer là null")
    context_docs: list[str] = []
    for index, ctx in enumerate(contexts):
        cwhere = f"{where} reference_contexts[{index}]"
        if not isinstance(ctx, dict) or set(ctx) != set(CONTEXT_KEYS):
            errors.append(f"{cwhere}: phải có đúng {', '.join(CONTEXT_KEYS)}")
            continue
        if not all(isinstance(ctx[key], str) and ctx[key] for key in CONTEXT_KEYS):
            errors.append(f"{cwhere}: các trường phải là chuỗi không rỗng")
            continue
        doc = manifest.get((ctx["doc_id"], ctx["version"]))
        if doc is None:
            errors.append(f"{cwhere}: {ctx['doc_id']}/{ctx['version']} không có trong manifest")
            continue
        context_docs.append(ctx["doc_id"])
        source = texts.get(doc["file"])
        if source is not None and normalize_ws(ctx["text"]) not in source:
            errors.append(f"{cwhere}: text không là chuỗi con của {doc['file']}")
    if behavior == "answer" and context_docs and set(citations) != set(context_docs):
        errors.append(f"{where}: expected_citation_doc_ids phải khớp doc_id của reference_contexts")


ROLE_RANK = {"student": 0, "lecturer": 1, "admin": 2}


def consistency(
    name: str,
    rows: list[dict[str, Any]],
    manifest: dict[tuple[str, str], dict[str, Any]],
    errors: list[str],
    warnings: list[str],
) -> None:
    """Đối chiếu nhãn `answer` với quyền đọc (lỗi), khóa và hiệu lực (cảnh báo)."""
    for row in rows:
        if row.get("expected_behavior") != "answer" or not isinstance(row.get("persona"), dict):
            continue
        sid = row.get("sample_id", "?")
        role = row["persona"].get("role")
        cohort = row["persona"].get("cohort")
        as_of = row.get("as_of_date")
        for ctx in row.get("reference_contexts", []):
            doc = manifest.get((ctx.get("doc_id"), ctx.get("version")))
            if doc is None:
                continue
            if role in ROLE_RANK and ROLE_RANK[role] < ROLE_RANK[doc["access_role"]]:
                errors.append(f"{name}:{sid}: role {role} không đủ quyền đọc {doc['doc_id']}")
            if not doc["context_enabled"]:
                errors.append(f"{name}:{sid}: dùng tài liệu tắt context {doc['doc_id']}")
            if cohort and doc["cohorts"] and cohort not in doc["cohorts"]:
                warnings.append(
                    f"{name}:{sid}: khóa {cohort} ngoài phạm vi {doc['doc_id']}/{doc['version']}"
                )
            if _is_date(as_of):
                if as_of < doc["effective_date"] or (
                    doc["expires_on"] and as_of >= doc["expires_on"]
                ):
                    warnings.append(
                        f"{name}:{sid}: as_of_date {as_of} ngoài hiệu lực "
                        f"{doc['doc_id']}/{doc['version']}"
                    )


def check_ratios(rows: list[dict[str, Any]], name: str, errors: list[str]) -> None:
    total = len(rows)
    counts = Counter(row.get("category") for row in rows)
    for category, target in TARGET_RATIO.items():
        pct = 100.0 * counts.get(category, 0) / total if total else 0.0
        if abs(pct - target) > RATIO_TOLERANCE:
            errors.append(
                f"{name}: tỷ lệ {category} = {pct:.1f}% lệch quá ±{RATIO_TOLERANCE:g} điểm "
                f"so với {target}%"
            )


def check_boundary(
    dev: list[dict[str, Any]], test: list[dict[str, Any]], errors: list[str]
) -> None:
    seen: dict[str, str] = {}
    for rows in (dev, test):
        for row in rows:
            question = row.get("question")
            sid = row.get("sample_id", "?")
            if not isinstance(question, str):
                continue
            key = question_key(question)
            if key in seen:
                errors.append(f"câu hỏi trùng: {sid} và {seen[key]}")
            else:
                seen[key] = f"{sid}"
    for d in dev:
        for t in test:
            dq, tq = d.get("question"), t.get("question")
            if not isinstance(dq, str) or not isinstance(tq, str):
                continue
            if question_key(dq) == question_key(tq):
                continue
            score = jaccard(dq, tq)
            if score >= JACCARD_LIMIT:
                errors.append(
                    f"gần trùng dev/test (Jaccard {score:.2f}): {d.get('sample_id')} và "
                    f"{t.get('sample_id')}"
                )


def load_version(data_dir: Path) -> dict[str, Any] | None:
    path = data_dir / "VERSION.json"
    if not path.exists():
        return None
    value: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return value


def check_version(data_dir: Path, errors: list[str], require: bool) -> dict[str, Any] | None:
    try:
        version = load_version(data_dir)
    except json.JSONDecodeError as exc:
        errors.append(f"VERSION.json: JSON không hợp lệ ({exc.msg})")
        return None
    if version is None:
        if require:
            errors.append("VERSION.json: thiếu tệp (chạy với --freeze)")
        return None
    needed = (
        "dataset_version",
        "frozen",
        "dev_frozen",
        "test_frozen",
        "frozen_at",
        "sha256",
    )
    missing = [key for key in needed if key not in version]
    if missing:
        errors.append(f"VERSION.json: thiếu trường {', '.join(missing)}")
        return version
    hashes = version["sha256"]
    files = {
        "dev": "dev.jsonl",
        "test": "test.jsonl",
        "corpus_manifest": "corpus_manifest.json",
    }
    enforced = {
        "dev": bool(version["dev_frozen"]),
        "test": bool(version["test_frozen"]),
        "corpus_manifest": bool(version["test_frozen"]),
    }
    for key, filename in files.items():
        if not enforced[key]:
            continue
        path = data_dir / filename
        if not path.exists():
            errors.append(f"VERSION.json: thiếu tệp đã đóng băng {filename}")
        elif sha256_file(path) != hashes.get(key):
            errors.append(f"{filename}: sha256 lệch với VERSION.json (tệp đã đóng băng bị sửa)")
    return version


def validate(
    data_dir: Path = DATA_DIR,
    root: Path = ROOT,
    require_version: bool = False,
    warnings: list[str] | None = None,
) -> list[str]:
    errors: list[str] = []
    warn: list[str] = warnings if warnings is not None else []
    manifest = load_manifest(data_dir, errors)
    texts = check_manifest_files(manifest, root, errors)
    sets: dict[str, list[dict[str, Any]]] = {}
    for name in ("dev", "test"):
        rows = load_jsonl(data_dir / f"{name}.jsonl", errors)
        sets[name] = rows
        low, high = SIZE_RANGE[name]
        if not low <= len(rows) <= high:
            errors.append(f"{name}.jsonl: có {len(rows)} mẫu, cần {low}-{high}")
        for row in rows:
            check_sample(f"{name}.jsonl", row, manifest, texts, errors)
        consistency(f"{name}.jsonl", rows, manifest, errors, warn)
        if name == "test":
            check_ratios(rows, "test.jsonl", errors)
    ids: dict[str, str] = {}
    for name, rows in sets.items():
        for row in rows:
            sid = row.get("sample_id")
            if isinstance(sid, str):
                if sid in ids:
                    errors.append(f"sample_id trùng: {sid} ({ids[sid]} và {name}.jsonl)")
                ids[sid] = f"{name}.jsonl"
    check_boundary(sets["dev"], sets["test"], errors)
    check_version(data_dir, errors, require_version)
    return errors


def freeze(data_dir: Path, scope: str, dataset_version: str | None, today: dt.date) -> str | None:
    """Ghi VERSION.json. Trả thông báo lỗi nếu không thể đóng băng."""
    old = load_version(data_dir)
    hashes = {
        "dev": sha256_file(data_dir / "dev.jsonl"),
        "test": sha256_file(data_dir / "test.jsonl"),
        "corpus_manifest": sha256_file(data_dir / "corpus_manifest.json"),
    }
    dev_frozen = bool(old and old.get("dev_frozen")) or scope in ("dev", "all")
    test_frozen = bool(old and old.get("test_frozen")) or scope in ("test", "all")
    version = dataset_version or (old["dataset_version"] if old else "1.0.0")
    if old:
        was_dev, was_test = bool(old.get("dev_frozen")), bool(old.get("test_frozen"))
        changed = (was_dev and hashes["dev"] != old["sha256"].get("dev")) or (
            was_test
            and (
                hashes["test"] != old["sha256"].get("test")
                or hashes["corpus_manifest"] != old["sha256"].get("corpus_manifest")
            )
        )
        if changed and version == old["dataset_version"]:
            return "tập đã đóng băng bị sửa: cần --dataset-version mới để đóng băng lại"
    payload = {
        "dataset_version": version,
        "frozen": test_frozen,
        "dev_frozen": dev_frozen,
        "test_frozen": test_frozen,
        "frozen_at": today.isoformat() if (dev_frozen or test_frozen) else None,
        "sha256": hashes,
    }
    (data_dir / "VERSION.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--freeze",
        nargs="?",
        const="test",
        choices=("test", "dev", "all"),
        default=None,
    )
    parser.add_argument("--dataset-version", default=None)
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    warnings: list[str] = []
    errors = validate(args.data_dir, args.root, warnings=warnings)
    for warning in dict.fromkeys(warnings):
        print(f"CẢNH BÁO: {warning}", file=sys.stderr)
    # Khi đóng băng lại, lỗi băm lệch được xử lý trong freeze() bằng quy tắc phiên bản.
    blocking = [e for e in errors if "sha256 lệch với VERSION.json" not in e or not args.freeze]
    if blocking:
        for error in blocking:
            print(f"LỖI: {error}", file=sys.stderr)
        print(f"{len(blocking)} lỗi", file=sys.stderr)
        return 1
    if args.freeze:
        problem = freeze(args.data_dir, args.freeze, args.dataset_version, dt.date.today())
        if problem:
            print(f"LỖI: {problem}", file=sys.stderr)
            return 1
        print(f"đã đóng băng ({args.freeze}), ghi VERSION.json")
        return 0
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
