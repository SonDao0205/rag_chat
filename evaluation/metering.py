"""Đếm token và chi phí ở tầng harness, không sửa `backend/app`.

`ModelClient` của backend không trả usage (`ModelReply` chỉ có content, model, role,
used_fallback, duration_ms). Harness bọc `ModelClient`, ước lượng token từ chữ và ghi theo
vai trò. Giới hạn:
- Ước lượng, không phải số liệu của nhà cung cấp.
- `HttpModelClient` tự retry bên trong một lần `complete`; harness chỉ thấy một lần gọi nên
  không đếm được lượt retry nội bộ. Lần gọi dùng model dự phòng được đánh dấu qua
  `ModelReply.used_fallback` (token của lần thử hỏng trước đó không thấy được).
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.models import ChatMessage, ModelClient, ModelReply, ModelRole, ResponseFormat

CHARS_PER_TOKEN = 3.0
ROLES = tuple(role.value for role in ModelRole)
NO_PRICE_NOTE = "chưa có đơn giá"


def estimate_tokens(text: str) -> int:
    """Ước lượng token: ceil(số ký tự / 3). Tiếng Việt có dấu tốn token hơn tiếng Anh."""
    return math.ceil(len(text) / CHARS_PER_TOKEN) if text else 0


@dataclass(slots=True)
class RoleUsage:
    calls: int = 0
    fallback_calls: int = 0
    failed_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass(slots=True)
class UsageLedger:
    roles: dict[str, RoleUsage] = field(default_factory=lambda: {r: RoleUsage() for r in ROLES})

    def record(
        self, role: str, *, input_tokens: int, output_tokens: int, fallback: bool, failed: bool
    ) -> None:
        usage = self.roles.setdefault(role, RoleUsage())
        usage.calls += 1
        usage.fallback_calls += int(fallback)
        usage.failed_calls += int(failed)
        usage.input_tokens += input_tokens
        usage.output_tokens += output_tokens

    def snapshot(self) -> dict[str, RoleUsage]:
        return {
            role: RoleUsage(
                u.calls, u.fallback_calls, u.failed_calls, u.input_tokens, u.output_tokens
            )
            for role, u in self.roles.items()
        }

    def reset(self) -> None:
        self.roles = {r: RoleUsage() for r in ROLES}


class MeteredModel:
    """Bọc một `ModelClient`, ghi token ước lượng vào `UsageLedger` rồi trả nguyên kết quả."""

    def __init__(self, inner: ModelClient, ledger: UsageLedger) -> None:
        self._inner = inner
        self._ledger = ledger

    async def complete(
        self,
        role: ModelRole,
        messages: Sequence[ChatMessage],
        *,
        response_format: ResponseFormat | None = None,
        deadline: float | None = None,
        request_id: str | None = None,
    ) -> ModelReply:
        tokens_in = sum(estimate_tokens(m.content) for m in messages)
        try:
            reply = await self._inner.complete(
                role,
                messages,
                response_format=response_format,
                deadline=deadline,
                request_id=request_id,
            )
        except Exception:
            self._ledger.record(
                ModelRole(role).value,
                input_tokens=tokens_in,
                output_tokens=0,
                fallback=False,
                failed=True,
            )
            raise
        self._ledger.record(
            ModelRole(role).value,
            input_tokens=tokens_in,
            output_tokens=estimate_tokens(reply.content),
            fallback=reply.used_fallback,
            failed=False,
        )
        return reply


@dataclass(frozen=True, slots=True)
class Price:
    input: float = 0.0
    output: float = 0.0


@dataclass(frozen=True, slots=True)
class Pricing:
    currency: str
    unit_tokens: int
    roles: dict[str, Price]
    note: str

    @property
    def priced(self) -> bool:
        return any(p.input > 0 or p.output > 0 for p in self.roles.values())

    @classmethod
    def load(cls, path: Path) -> Pricing:
        raw: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        roles = {
            role: Price(float(item.get("input", 0)), float(item.get("output", 0)))
            for role, item in (raw.get("roles") or {}).items()
        }
        return cls(
            currency=str(raw.get("currency", "USD")),
            unit_tokens=int(raw.get("unit_tokens", 1_000_000)),
            roles=roles,
            note=str(raw.get("note", "")),
        )


def cost_report(usage: dict[str, RoleUsage], pricing: Pricing, *, requests: int) -> dict[str, Any]:
    """Token và chi phí theo vai trò. Chi phí 0 khi đơn giá chưa điền (kèm ghi chú)."""
    per_role: dict[str, Any] = {}
    total_cost = 0.0
    total_in = total_out = 0
    for role, item in usage.items():
        price = pricing.roles.get(role, Price())
        cost = (
            item.input_tokens * price.input + item.output_tokens * price.output
        ) / pricing.unit_tokens
        total_cost += cost
        total_in += item.input_tokens
        total_out += item.output_tokens
        per_role[role] = {
            "calls": item.calls,
            "fallback_calls": item.fallback_calls,
            "failed_calls": item.failed_calls,
            "input_tokens": item.input_tokens,
            "output_tokens": item.output_tokens,
            "cost": round(cost, 6),
        }
    return {
        "currency": pricing.currency,
        "priced": pricing.priced,
        "pricing_note": pricing.note if pricing.priced else NO_PRICE_NOTE,
        "estimated": True,
        "requests": requests,
        "roles": per_role,
        "total": {
            "input_tokens": total_in,
            "output_tokens": total_out,
            "cost": round(total_cost, 6),
            "cost_per_request": round(total_cost / requests, 6) if requests else None,
        },
    }
