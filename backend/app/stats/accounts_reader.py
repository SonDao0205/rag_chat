"""Giao diện đọc số tài khoản cho GET /admin/stats.

P1-A sở hữu bảng accounts. Gói stats không tự định nghĩa lại truy vấn
tài khoản mà nhận AccountStatsReader. Khi P1-A công bố repository, người
ghép truyền bộ đọc đó vào StatsService. Lớp SqlAccountStatsReader bên
dưới là bản tạm dùng đúng cột đã chốt trong docs/DATABASE.md để kiểm thử
trước khi ghép.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from app.core.db import DbConnection


@dataclass(frozen=True)
class AccountCounts:
    """Số tài khoản theo trạng thái và role."""

    total: int = 0
    by_status: dict[str, int] = field(default_factory=dict)
    by_role: dict[str, int] = field(default_factory=dict)

    def as_payload(self) -> dict[str, object]:
        return {
            "total": self.total,
            "by_status": dict(self.by_status),
            "by_role": dict(self.by_role),
        }


class AccountStatsReader(Protocol):
    """Đọc số tài khoản từ nguồn P1-A."""

    def read_counts(self, connection: DbConnection) -> AccountCounts: ...


class SqlAccountStatsReader:
    """Bộ đọc tạm theo bảng accounts cho tới khi P1-A công bố repository."""

    def read_counts(self, connection: DbConnection) -> AccountCounts:
        rows = connection.execute(
            """
            SELECT status, role, count(*)
            FROM accounts
            GROUP BY status, role
            """
        ).fetchall()
        by_status: dict[str, int] = {}
        by_role: dict[str, int] = {}
        total = 0
        for status, role, count in rows:
            amount = int(count)
            total += amount
            by_status[str(status)] = by_status.get(str(status), 0) + amount
            by_role[str(role)] = by_role.get(str(role), 0) + amount
        return AccountCounts(total=total, by_status=by_status, by_role=by_role)
