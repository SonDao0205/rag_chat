"""Chọn phiên bản đủ điều kiện (P2-D.2), hàm thuần."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from app.documents.catalog.models import VersionRecord
from app.documents.catalog.selection import current_version, select_eligible

TODAY = date(2026, 6, 1)
NOW = datetime(2026, 1, 1, tzinfo=UTC)


def ver(
    version_id: str,
    *,
    doc_id: str = "d1",
    eff: date = date(2026, 1, 1),
    exp: date | None = None,
    cohorts: tuple[str, ...] = (),
    status: str = "published",
    role: str = "student",
    ctx: bool = True,
    group_ctx: bool = True,
) -> VersionRecord:
    return VersionRecord(
        version_id=version_id,
        doc_id=doc_id,
        version=version_id,
        title="t",
        issuer="i",
        cohorts=cohorts,
        effective_date=eff,
        expires_on=exp,
        publish_status=status,
        file_hash="sha256:x",
        file_path=None,
        source_note=None,
        created_at=NOW + timedelta(minutes=len(version_id)),
        updated_at=NOW,
        access_role=role,
        context_enabled=ctx,
        group_context_enabled=group_ctx,
        group_id="g",
    )


def ids(items: list[VersionRecord]) -> list[str]:
    return [item.version_id for item in items]


def pick(
    cands: list[VersionRecord], *, role: str = "student", cohort: str | None = None
) -> list[str]:
    return ids(select_eligible(cands, role=role, cohort=cohort, today=TODAY))


def test_future_version_not_used_yet() -> None:
    old = ver("a", eff=date(2026, 1, 1))
    future = ver("b", eff=date(2026, 7, 1))
    assert pick([old, future]) == ["a"]


def test_old_version_loaded_late_does_not_override_newer() -> None:
    newer = ver("new", eff=date(2026, 5, 1))
    older = ver("old", eff=date(2026, 2, 1))
    assert pick([newer, older]) == ["new"]


def test_expired_version_does_not_fall_back() -> None:
    older = ver("old", eff=date(2026, 1, 1))
    expired = ver("exp", eff=date(2026, 3, 1), exp=date(2026, 5, 1))
    assert pick([older, expired]) == []


def test_expires_on_is_first_day_not_applicable() -> None:
    v = ver("a", exp=TODAY)
    assert pick([v]) == []
    assert current_version([ver("b", exp=TODAY + timedelta(days=1))], None, TODAY) is not None


def test_cohort_scope_preferred_over_general() -> None:
    general = ver("gen", eff=date(2026, 5, 1))
    scoped = ver("k22", eff=date(2026, 2, 1), cohorts=("K2022",))
    assert pick([general, scoped], cohort="K2022") == ["k22"]
    assert pick([general, scoped], cohort="K2023") == ["gen"]
    assert pick([general, scoped], cohort=None) == ["gen"]


def test_scoped_not_yet_effective_falls_to_general() -> None:
    general = ver("gen")
    scoped = ver("k22", eff=date(2026, 9, 1), cohorts=("K2022",))
    assert pick([general, scoped], cohort="K2022") == ["gen"]


def test_only_cohort_scoped_documents_hidden_from_other_cohort() -> None:
    scoped = ver("k22", cohorts=("K2022",))
    assert pick([scoped], cohort="K2023") == []
    assert pick([scoped], cohort=None) == []


def test_pending_never_selected() -> None:
    assert pick([ver("a", status="pending")]) == []


def test_role_gates() -> None:
    student_doc = ver("s", role="student", doc_id="d1")
    lecturer_doc = ver("l", role="lecturer", doc_id="d2")
    admin_doc = ver("a", role="admin", doc_id="d3")
    cands = [student_doc, lecturer_doc, admin_doc]
    assert pick(cands, role="student") == ["s"]
    assert pick(cands, role="lecturer") == ["s", "l"]
    assert pick(cands, role="admin") == ["s", "l", "a"]


def test_context_flags_of_group_and_document() -> None:
    assert pick([ver("a", ctx=False)]) == []
    assert pick([ver("a", group_ctx=False)]) == []
    assert pick([ver("a", ctx=False), ver("b", doc_id="d2")]) == ["b"]
