"""`python -m evaluation.citation_score <csv>`: tỷ lệ khẳng định có trích dẫn đúng."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from evaluation.citation import score_review
from evaluation.thresholds import EXIT_FAILED, EXIT_OK, EXIT_USAGE, THRESHOLD_BY_KEY


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="evaluation.citation_score", description=__doc__)
    parser.add_argument("csv", type=Path, help="citation_review.csv đã điền cột `correct`")
    parser.add_argument("--json", action="store_true", help="in kết quả dạng JSON")
    args = parser.parse_args(argv)
    try:
        result = score_review(args.csv)
    except (OSError, ValueError) as error:
        print(f"Không đọc được CSV: {error}", file=sys.stderr)
        return EXIT_USAGE
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(
            f"Đã chấm {result['graded']}/{result['rows']} dòng: "
            f"đúng {result['correct']}, sai {result['wrong']}, "
            f"bỏ trống {result['blank']}, không hợp lệ {result['invalid']}"
        )
        if result["accuracy"] is None:
            print("Trích dẫn đúng: chưa đo được (chưa có dòng nào được chấm)")
        else:
            limit = THRESHOLD_BY_KEY["citation_accuracy"].limit
            print(f"Trích dẫn đúng: {result['accuracy']:.1%} (ngưỡng đề xuất {limit:.0%})")
    if result["accuracy"] is None:
        return EXIT_FAILED
    return (
        EXIT_OK
        if result["accuracy"] >= THRESHOLD_BY_KEY["citation_accuracy"].limit
        else EXIT_FAILED
    )


if __name__ == "__main__":
    raise SystemExit(main())
