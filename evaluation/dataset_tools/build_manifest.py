"""Dựng `corpus_manifest.json` từ danh mục tài liệu và băm tệp (chỉ stdlib).

Chạy: python evaluation/dataset_tools/build_manifest.py
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "evaluation" / "data"
FIX = "fixtures/documents/files/"
COR = "evaluation/data/corpus/"

# (doc_id, version, file, access_role, cohorts, effective_date, expires_on, group, context_enabled)
DOCS: list[tuple[str, str, str, str, list[str], str, str | None, str, bool]] = [
    (
        "doc_quy_che_dao_tao",
        "2025.1",
        FIX + "quy-che-dao-tao-mau-2025.1.txt",
        "student",
        ["K2021"],
        "2025-09-01",
        "2026-09-01",
        "quy_che",
        True,
    ),
    (
        "doc_quy_che_dao_tao",
        "2026.1",
        FIX + "quy-che-dao-tao-mau-2026.1.txt",
        "student",
        ["K2022"],
        "2026-09-01",
        None,
        "quy_che",
        True,
    ),
    (
        "doc_hoc_phi",
        "2025.1",
        COR + "hoc-phi-mau-2025-2026.txt",
        "student",
        [],
        "2025-09-01",
        "2026-09-01",
        "hoc_phi",
        True,
    ),
    (
        "doc_hoc_phi",
        "2026.1",
        FIX + "hoc-phi-mau-2026-2027.txt",
        "student",
        [],
        "2026-09-01",
        None,
        "hoc_phi",
        True,
    ),
    (
        "doc_hoc_bong",
        "2025.1",
        COR + "quy-che-hoc-bong-mau-2025.1.docx",
        "student",
        [],
        "2025-09-01",
        "2026-09-01",
        "hoc_bong",
        True,
    ),
    (
        "doc_hoc_bong",
        "2026.1",
        FIX + "quy-che-hoc-bong-mau.docx",
        "student",
        [],
        "2026-09-01",
        None,
        "hoc_bong",
        True,
    ),
    (
        "doc_hoc_bong_doanh_nghiep",
        "2026.1",
        COR + "hoc-bong-doanh-nghiep-k2023.docx",
        "student",
        ["K2023"],
        "2026-09-01",
        "2026-12-01",
        "hoc_bong",
        True,
    ),
    (
        "doc_thu_tuc_bang_diem",
        "2026.1",
        FIX + "thu-tuc-cap-bang-diem-mau.pdf",
        "student",
        [],
        "2026-01-01",
        None,
        "thu_tuc",
        True,
    ),
    (
        "doc_thu_tuc_xac_nhan",
        "2026.1",
        COR + "thu-tuc-xac-nhan-sinh-vien-mau.txt",
        "student",
        [],
        "2026-01-01",
        None,
        "thu_tuc",
        True,
    ),
    (
        "doc_huong_dan_dang_ky",
        "2026.1",
        COR + "huong-dan-dang-ky-hoc-phan-mau.pdf",
        "student",
        [],
        "2026-01-01",
        None,
        "thu_tuc",
        True,
    ),
    (
        "doc_lich_dang_ky",
        "2026.1",
        FIX + "thong-bao-lich-chung-mau.txt",
        "student",
        [],
        "2026-08-01",
        "2026-08-16",
        "thong_bao",
        True,
    ),
    (
        "doc_nop_hoc_phi_hk1",
        "2026.1",
        COR + "thong-bao-nop-hoc-phi-hk1-2026.txt",
        "student",
        [],
        "2026-09-01",
        "2026-10-16",
        "thong_bao",
        True,
    ),
    (
        "doc_quy_che_thi",
        "2026.1",
        COR + "quy-che-thi-mau-2026.1.txt",
        "student",
        [],
        "2026-06-01",
        None,
        "quy_che",
        True,
    ),
    (
        "doc_quy_dinh_hoc_lai",
        "2026.1",
        COR + "quy-dinh-hoc-lai-cai-thien-mau.txt",
        "student",
        [],
        "2026-01-01",
        None,
        "quy_che",
        True,
    ),
    (
        "doc_chuan_ngoai_ngu",
        "2026.1",
        COR + "chuan-ngoai-ngu-dau-ra-mau.txt",
        "student",
        [],
        "2026-01-01",
        None,
        "quy_che",
        True,
    ),
    (
        "doc_cham_diem",
        "2026.1",
        FIX + "quy-trinh-cham-diem-giang-vien-mau.txt",
        "lecturer",
        [],
        "2026-06-01",
        None,
        "giang_vien",
        True,
    ),
    (
        "doc_huong_dan_giang_vien",
        "2026.1",
        COR + "huong-dan-giang-vien-nhap-diem-mau.txt",
        "lecturer",
        [],
        "2026-06-01",
        None,
        "giang_vien",
        True,
    ),
    (
        "doc_du_thao_hoc_phi",
        "2027.0",
        COR + "du-thao-hoc-phi-2027-2028.txt",
        "student",
        [],
        "2026-10-01",
        None,
        "du_thao",
        False,
    ),
]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build() -> dict[str, object]:
    documents = []
    for doc_id, version, file, role, cohorts, eff, exp, group, ctx in DOCS:
        documents.append(
            {
                "doc_id": doc_id,
                "version": version,
                "file": file,
                "access_role": role,
                "cohorts": cohorts,
                "effective_date": eff,
                "expires_on": exp,
                "group": group,
                "context_enabled": ctx,
                "sha256": sha256_file(ROOT / file),
            }
        )
    return {"manifest_version": "1.0.0", "documents": documents}


def main() -> None:
    target = DATA / "corpus_manifest.json"
    target.write_text(json.dumps(build(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"đã ghi {target.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
