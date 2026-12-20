"""Đọc dữ liệu đánh giá của W1 (`evaluation/data/`) và kiểm tra hợp đồng dữ liệu.

Hợp đồng: `dev.jsonl`, `test.jsonl`, `corpus_manifest.json`, `VERSION.json`.
Thư mục dữ liệu do W1 sở hữu; module này chỉ đọc.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from evaluation import REPO_DIR

CATEGORIES = ("direct", "synthesis", "out_of_scope", "ambiguous")
BEHAVIORS = ("answer", "refuse", "clarify")
ROLES = ("student", "lecturer", "admin")
SPLITS = ("dev", "test")

# W1 ghi `frozen`, đặc tả W2 ghi `test_frozen`. Chấp nhận cả hai.
FROZEN_KEYS = ("test_frozen", "frozen")


class DatasetError(Exception):
    """Dữ liệu thiếu hoặc sai hợp đồng. Thông báo không chứa nội dung câu hỏi."""


@dataclass(frozen=True, slots=True)
class Persona:
    role: str
    cohort: str | None


@dataclass(frozen=True, slots=True)
class ReferenceContext:
    doc_id: str
    version: str
    locator: str
    text: str


@dataclass(frozen=True, slots=True)
class Sample:
    sample_id: str
    question: str
    category: str
    expected_behavior: str
    persona: Persona
    as_of_date: str | None
    reference_answer: str
    reference_contexts: tuple[ReferenceContext, ...]
    expected_citation_doc_ids: tuple[str, ...]
    notes: str
    supplement: str | None = None  # tùy chọn: câu bổ sung khi hệ thống hỏi làm rõ

    @property
    def needs_answer(self) -> bool:
        return self.expected_behavior == "answer"


@dataclass(frozen=True, slots=True)
class ManifestDoc:
    doc_id: str
    version: str
    file: str
    access_role: str
    cohorts: tuple[str, ...]
    effective_date: str
    expires_on: str | None
    group: str | None
    context_enabled: bool
    sha256: str | None
    title: str | None = None
    issuer: str | None = None


@dataclass(frozen=True, slots=True)
class DatasetVersion:
    dataset_version: str
    frozen_keys: dict[str, bool] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def test_frozen(self) -> bool:
        """Đóng băng khi có ít nhất một khóa và mọi khóa có mặt đều là true."""
        return bool(self.frozen_keys) and all(self.frozen_keys.values())

    @property
    def key_discrepancy(self) -> str | None:
        if not self.frozen_keys:
            return "VERSION.json không có khóa `test_frozen` hay `frozen`."
        if len(self.frozen_keys) > 1 and len(set(self.frozen_keys.values())) > 1:
            return "`test_frozen` và `frozen` mâu thuẫn nhau; coi là chưa đóng băng."
        if "test_frozen" not in self.frozen_keys:
            return (
                "VERSION.json dùng khóa `frozen` (đặc tả W1); đặc tả W2 ghi `test_frozen`. "
                "Harness chấp nhận cả hai."
            )
        return None


@dataclass(frozen=True, slots=True)
class Dataset:
    root: Path
    split: str
    version: DatasetVersion
    samples: tuple[Sample, ...]
    manifest: tuple[ManifestDoc, ...]
    bundled_fixture: bool = False

    def counts(self) -> dict[str, Any]:
        return {
            "total": len(self.samples),
            "by_category": dict(Counter(s.category for s in self.samples)),
            "by_expected_behavior": dict(Counter(s.expected_behavior for s in self.samples)),
        }

    def resolve_file(self, doc: ManifestDoc) -> Path:
        name = Path(doc.file)
        candidates = (
            self.root / "corpus" / name,
            self.root / name,
            self.root / "corpus" / name.name,
            REPO_DIR / "fixtures" / "documents" / "files" / name.name,
            REPO_DIR / "fixtures" / "documents" / name,
        )
        for path in candidates:
            if path.is_file():
                return path
        raise DatasetError(f"Không tìm thấy tệp nguồn của {doc.doc_id}@{doc.version}: {doc.file}")


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise DatasetError(f"Thiếu tệp dữ liệu: {path.name}") from None
    except json.JSONDecodeError as error:
        raise DatasetError(f"{path.name} không phải JSON hợp lệ (dòng {error.lineno})") from None


def read_version(root: Path) -> DatasetVersion:
    raw = _read_json(root / "VERSION.json")
    if not isinstance(raw, dict) or not isinstance(raw.get("dataset_version"), str):
        raise DatasetError("VERSION.json thiếu `dataset_version`")
    keys = {key: raw[key] is True for key in FROZEN_KEYS if key in raw}
    return DatasetVersion(dataset_version=raw["dataset_version"], frozen_keys=keys, raw=raw)


def _require(row: dict[str, Any], key: str, where: str) -> Any:
    if key not in row:
        raise DatasetError(f"{where}: thiếu trường `{key}`")
    return row[key]


def _choice(value: Any, allowed: tuple[str, ...], key: str, where: str) -> str:
    if value not in allowed:
        raise DatasetError(f"{where}: `{key}` phải thuộc {list(allowed)}")
    return str(value)


def parse_sample(row: dict[str, Any], where: str) -> Sample:
    persona = _require(row, "persona", where)
    if not isinstance(persona, dict):
        raise DatasetError(f"{where}: `persona` phải là đối tượng")
    contexts = tuple(
        ReferenceContext(
            doc_id=str(item.get("doc_id", "")),
            version=str(item.get("version", "")),
            locator=str(item.get("locator", "")),
            text=str(item.get("text", "")),
        )
        for item in (row.get("reference_contexts") or [])
    )
    cohort = persona.get("cohort")
    supplement = row.get("supplement")
    return Sample(
        sample_id=str(_require(row, "sample_id", where)),
        question=str(_require(row, "question", where)),
        category=_choice(_require(row, "category", where), CATEGORIES, "category", where),
        expected_behavior=_choice(
            _require(row, "expected_behavior", where), BEHAVIORS, "expected_behavior", where
        ),
        persona=Persona(
            role=_choice(_require(persona, "role", where), ROLES, "persona.role", where),
            cohort=str(cohort) if cohort else None,
        ),
        as_of_date=str(row["as_of_date"]) if row.get("as_of_date") else None,
        reference_answer=str(row.get("reference_answer") or ""),
        reference_contexts=contexts,
        expected_citation_doc_ids=tuple(str(x) for x in row.get("expected_citation_doc_ids") or []),
        notes=str(row.get("notes") or ""),
        supplement=str(supplement) if supplement else None,
    )


def load_samples(path: Path) -> tuple[Sample, ...]:
    if not path.is_file():
        raise DatasetError(f"Thiếu tệp dữ liệu: {path.name}")
    samples: list[Sample] = []
    seen: set[str] = set()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        where = f"{path.name}:{number}"
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            raise DatasetError(f"{where}: không phải JSON hợp lệ") from None
        if not isinstance(row, dict):
            raise DatasetError(f"{where}: mỗi dòng phải là một đối tượng JSON")
        sample = parse_sample(row, where)
        if sample.sample_id in seen:
            raise DatasetError(f"{where}: trùng sample_id {sample.sample_id}")
        seen.add(sample.sample_id)
        samples.append(sample)
    if not samples:
        raise DatasetError(f"{path.name} không có mẫu nào")
    return tuple(samples)


def load_manifest(path: Path) -> tuple[ManifestDoc, ...]:
    raw = _read_json(path)
    documents = raw.get("documents") if isinstance(raw, dict) else raw
    if not isinstance(documents, list) or not documents:
        raise DatasetError("corpus_manifest.json không có danh sách `documents`")
    result: list[ManifestDoc] = []
    for index, item in enumerate(documents, start=1):
        where = f"corpus_manifest.json[{index}]"
        if not isinstance(item, dict):
            raise DatasetError(f"{where}: phải là đối tượng")
        result.append(
            ManifestDoc(
                doc_id=str(_require(item, "doc_id", where)),
                version=str(_require(item, "version", where)),
                file=str(_require(item, "file", where)),
                access_role=_choice(
                    _require(item, "access_role", where), ROLES, "access_role", where
                ),
                cohorts=tuple(str(c) for c in item.get("cohorts") or []),
                effective_date=str(_require(item, "effective_date", where)),
                expires_on=str(item["expires_on"]) if item.get("expires_on") else None,
                group=str(item["group"]) if item.get("group") else None,
                context_enabled=item.get("context_enabled", True) is not False,
                sha256=item.get("sha256"),
                title=item.get("title"),
                issuer=item.get("issuer"),
            )
        )
    return tuple(result)


def load_dataset(root: Path, split: str, *, bundled_fixture: bool = False) -> Dataset:
    if split not in SPLITS:
        raise DatasetError(f"split phải là một trong {list(SPLITS)}")
    return Dataset(
        root=root,
        split=split,
        version=read_version(root),
        samples=load_samples(root / f"{split}.jsonl"),
        manifest=load_manifest(root / "corpus_manifest.json"),
        bundled_fixture=bundled_fixture,
    )


def check_split_allowed(version: DatasetVersion, split: str, *, mock: bool) -> str | None:
    """Trả thông báo từ chối nếu không được chạy `split`, ngược lại None."""
    if split != "test" or mock or version.test_frozen:
        return None
    return (
        "Từ chối chạy --split test: VERSION.json chưa có `test_frozen=true` (hoặc `frozen=true`). "
        "Đóng băng test set trước khi nghiệm thu; chỉ --mock được bỏ qua kiểm tra này."
    )
