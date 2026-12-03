#!/usr/bin/env python3
"""Kiểm tra cấu trúc fixture hợp đồng trong contracts/.

Mẫu hợp đồng được mô tả trong contracts/interfaces.md. Script chỉ dùng thư viện
chuẩn để chạy được trước khi cài dependency backend hoặc frontend.

Cách chạy: python3 scripts/check_contracts.py [thư_mục_contracts]
Mã thoát 0 khi mọi tệp hợp lệ, 1 khi có lỗi.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
COMMON_KEYS = ("contract", "kind", "version", "status", "source")
HTTP_KEYS = ("request", "responses")
INTERNAL_KEYS = ("producer", "consumers", "examples")
HTTP_METHODS = {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"}
STATUSES = {"draft", "approved"}
ERROR_BODY_KEYS = ("code", "message", "request_id")
VERSION_PATTERN = re.compile(r"^\d+\.\d+\.\d+$")
STATUSES_WITHOUT_BODY = {204, 304}


def expected_contract_name(path: Path, contracts_dir: Path) -> str:
    parts = path.relative_to(contracts_dir).with_suffix("").parts
    return ".".join(parts)


def check_http(data: dict, errors: list[str]) -> None:
    request = data["request"]
    if not isinstance(request, dict):
        errors.append("request phải là object")
        return
    if request.get("method") not in HTTP_METHODS:
        errors.append(f"request.method không hợp lệ: {request.get('method')!r}")
    path = request.get("path")
    if not isinstance(path, str) or not path.startswith("/"):
        errors.append("request.path phải là chuỗi bắt đầu bằng /")
    if request.get("content_type") == "multipart/form-data":
        parts = request.get("parts")
        if not isinstance(parts, list) or not parts:
            errors.append("request multipart cần danh sách request.parts")
        else:
            for part in parts:
                if not isinstance(part, dict) or not part.get("name") or not part.get("type"):
                    errors.append("mỗi phần multipart cần name và type")

    responses = data["responses"]
    if not isinstance(responses, list) or not responses:
        errors.append("responses phải là danh sách không rỗng")
        return
    seen_names: set[str] = set()
    for response in responses:
        if not isinstance(response, dict):
            errors.append("mỗi response phải là object")
            continue
        name = response.get("name")
        status = response.get("status")
        label = f"response {name!r}"
        if not isinstance(name, str) or not name:
            errors.append("response thiếu name")
        elif name in seen_names:
            errors.append(f"{label} bị trùng tên")
        else:
            seen_names.add(name)
        if not isinstance(status, int) or not 100 <= status <= 599:
            errors.append(f"{label} có status không hợp lệ: {status!r}")
            continue
        headers = response.get("headers", {})
        if not isinstance(headers, dict):
            errors.append(f"{label} có headers không phải object")
            headers = {}
        header_names = {key.lower() for key in headers}
        body = response.get("body")
        if "body" not in response and status not in STATUSES_WITHOUT_BODY:
            errors.append(f"{label} thiếu body")
        if status >= 400:
            if not isinstance(body, dict):
                errors.append(f"{label} lỗi cần body là object")
            else:
                missing = [key for key in ERROR_BODY_KEYS if key not in body]
                if missing:
                    errors.append(f"{label} lỗi thiếu khóa {', '.join(missing)}")
        if status == 429 and "retry-after" not in header_names:
            errors.append(f"{label} 429 thiếu header Retry-After")


def check_internal(data: dict, errors: list[str]) -> None:
    if not isinstance(data["producer"], str) or not data["producer"]:
        errors.append("producer phải là chuỗi không rỗng")
    consumers = data["consumers"]
    if not isinstance(consumers, list) or not consumers:
        errors.append("consumers phải là danh sách không rỗng")
    examples = data["examples"]
    if not isinstance(examples, list) or not examples:
        errors.append("examples phải là danh sách không rỗng")
        return
    seen_names: set[str] = set()
    for example in examples:
        if not isinstance(example, dict) or "value" not in example:
            errors.append("mỗi example cần name và value")
            continue
        name = example.get("name")
        if not isinstance(name, str) or not name:
            errors.append("example thiếu name")
        elif name in seen_names:
            errors.append(f"example {name!r} bị trùng tên")
        else:
            seen_names.add(name)


def check_file(path: Path, contracts_dir: Path) -> tuple[str | None, list[str]]:
    errors: list[str] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        return None, [f"không đọc được JSON UTF-8: {error}"]
    if not isinstance(data, dict):
        return None, ["gốc tệp phải là object"]

    missing = [key for key in COMMON_KEYS if key not in data]
    kind = data.get("kind")
    if kind == "http":
        missing += [key for key in HTTP_KEYS if key not in data]
    elif kind == "internal":
        missing += [key for key in INTERNAL_KEYS if key not in data]
    else:
        errors.append(f"kind phải là http hoặc internal: {kind!r}")
    if missing:
        errors.append(f"thiếu khóa {', '.join(missing)}")
        return data.get("contract"), errors

    contract = data["contract"]
    expected = expected_contract_name(path, contracts_dir)
    if contract != expected:
        errors.append(f"contract {contract!r} khác tên theo đường dẫn {expected!r}")
    is_internal_path = "internal" in path.relative_to(contracts_dir).parts
    if is_internal_path != (kind == "internal"):
        errors.append("hợp đồng internal phải nằm trong thư mục internal/ và ngược lại")
    if not isinstance(data["version"], str) or not VERSION_PATTERN.match(data["version"]):
        errors.append(f"version phải có dạng MAJOR.MINOR.PATCH: {data['version']!r}")
    if data["status"] not in STATUSES:
        errors.append(f"status phải thuộc {sorted(STATUSES)}: {data['status']!r}")
    source = data["source"]
    if not isinstance(source, list) or not source or not all(isinstance(item, str) for item in source):
        errors.append("source phải là danh sách chuỗi không rỗng")

    if kind == "http":
        check_http(data, errors)
    else:
        check_internal(data, errors)
    return contract, errors


def main() -> int:
    contracts_dir = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else REPO_ROOT / "contracts"
    files = sorted(contracts_dir.rglob("*.json"))
    if not files:
        print(f"LỖI: không có tệp hợp đồng nào trong {contracts_dir}")
        return 1

    interfaces_path = contracts_dir / "interfaces.md"
    interfaces_text = interfaces_path.read_text(encoding="utf-8") if interfaces_path.exists() else None
    failures = 0
    owners: dict[str, Path] = {}
    for path in files:
        relative = path.relative_to(REPO_ROOT) if path.is_relative_to(REPO_ROOT) else path
        contract, errors = check_file(path, contracts_dir)
        if isinstance(contract, str):
            if contract in owners:
                errors.append(f"contract trùng với {owners[contract]}")
            owners[contract] = relative
            if interfaces_text is not None and contract not in interfaces_text:
                errors.append("contract chưa có trong contracts/interfaces.md")
        for error in errors:
            print(f"LỖI {relative}: {error}")
        failures += bool(errors)

    if interfaces_text is None:
        print(f"LỖI: thiếu {interfaces_path}")
        failures += 1
    print(f"Đã kiểm tra {len(files)} hợp đồng, {failures} tệp lỗi.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
