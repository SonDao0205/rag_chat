"""So khóa và kiểu của response với ví dụ trong contracts/chat/*.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

CONTRACTS = Path(__file__).resolve().parents[3] / "contracts" / "chat"


def example_body(contract: str, name: str) -> Any:
    data = json.loads((CONTRACTS / f"{contract}.json").read_text(encoding="utf-8"))
    for response in data["responses"]:
        if response["name"] == name:
            return response["body"]
    raise KeyError(name)


def assert_same_shape(actual: Any, expected: Any, path: str = "$") -> None:
    """Khóa giống hệt, kiểu giống nhau. Ví dụ null thì không ràng buộc kiểu."""
    if expected is None:
        return
    if isinstance(expected, dict):
        assert isinstance(actual, dict), f"{path}: cần object, nhận {type(actual).__name__}"
        assert set(actual) == set(expected), f"{path}: khóa lệch {set(actual) ^ set(expected)}"
        for key, value in expected.items():
            assert_same_shape(actual[key], value, f"{path}.{key}")
    elif isinstance(expected, list):
        assert isinstance(actual, list), f"{path}: cần list"
        if expected:
            for index, item in enumerate(actual):
                assert_same_shape(item, expected[0], f"{path}[{index}]")
    elif isinstance(expected, bool):
        assert isinstance(actual, bool), f"{path}: cần bool"
    elif isinstance(expected, int | float):
        assert isinstance(actual, int | float), f"{path}: cần số"
    else:
        assert isinstance(actual, type(expected)), f"{path}: cần {type(expected).__name__}"
