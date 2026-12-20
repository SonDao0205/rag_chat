"""Test vòng đời mã làm rõ trên PostgreSQL thật."""

from __future__ import annotations

import threading
from typing import Any

import psycopg
import pytest

from app.chat.clarification import (
    ClarificationConflict,
    ClarificationNotFound,
    ClarificationService,
)

Conn = psycopg.Connection[tuple[object, ...]]
service = ClarificationService(ttl_minutes=30)


def make(connection: Conn, user_id: str = "usr_a", question: str = "Điều kiện tốt nghiệp?") -> Any:
    return service.create(connection, user_id=user_id, question=question, session_id="ses_1")


def test_create_stores_masked_question_and_ttl(connection: Conn) -> None:
    record = make(connection, question="Em B21DCCN001 hỏi điều kiện tốt nghiệp")
    assert record.clarification_id.startswith("cl_")
    assert "B21DCCN001" not in record.question
    assert record.field == "cohort"
    assert record.locked_at is None and record.consumed_at is None
    minutes = (record.expires_at - record.created_at).total_seconds() / 60
    assert 29.9 < minutes < 30.1


def test_claim_complete_flow_is_single_use(connection: Conn) -> None:
    record = make(connection)
    claimed, token = service.claim(connection, record.clarification_id, "usr_a")
    assert claimed.question == record.question
    assert claimed.locked_by == token
    service.complete(connection, record.clarification_id, "usr_a", token)
    with pytest.raises(ClarificationNotFound):
        service.claim(connection, record.clarification_id, "usr_a")


def test_unknown_code_is_404(connection: Conn) -> None:
    with pytest.raises(ClarificationNotFound) as caught:
        service.claim(connection, "cl_khong_co", "usr_a")
    assert caught.value.status_code == 404
    assert caught.value.code == "clarification_not_found"


def test_other_account_gets_404_not_409(connection: Conn) -> None:
    record = make(connection)
    with pytest.raises(ClarificationNotFound):
        service.claim(connection, record.clarification_id, "usr_b")
    service.claim(connection, record.clarification_id, "usr_a")
    with pytest.raises(ClarificationNotFound):
        service.claim(connection, record.clarification_id, "usr_b")


def test_expired_code_is_404(connection: Conn) -> None:
    record = make(connection)
    connection.execute(
        "UPDATE chat_clarifications SET expires_at = now() - interval '1 second' "
        "WHERE clarification_id = %s",
        (record.clarification_id,),
    )
    with pytest.raises(ClarificationNotFound):
        service.claim(connection, record.clarification_id, "usr_a")


def test_second_claim_while_locked_is_409(connection: Conn) -> None:
    record = make(connection)
    service.claim(connection, record.clarification_id, "usr_a")
    with pytest.raises(ClarificationConflict) as caught:
        service.claim(connection, record.clarification_id, "usr_a")
    assert caught.value.status_code == 409
    assert caught.value.code == "clarification_conflict"


def test_concurrent_claims_exactly_one_wins(schema_dsn: str, connection: Conn) -> None:
    record = make(connection)
    barrier = threading.Barrier(2)
    outcomes: list[str] = []

    def attempt() -> None:
        with psycopg.connect(schema_dsn, autocommit=True) as own:
            barrier.wait()
            try:
                service.claim(own, record.clarification_id, "usr_a")
                outcomes.append("won")
            except ClarificationConflict:
                outcomes.append("conflict")

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(outcomes) == ["conflict", "won"]


def test_release_allows_resend(connection: Conn) -> None:
    record = make(connection)
    _, token = service.claim(connection, record.clarification_id, "usr_a")
    assert service.release(connection, record.clarification_id, "usr_a", token) is True
    again, new_token = service.claim(connection, record.clarification_id, "usr_a")
    assert again.clarification_id == record.clarification_id
    assert new_token != token


def test_release_with_stale_token_does_not_unlock_new_holder(connection: Conn) -> None:
    record = make(connection)
    _, token = service.claim(connection, record.clarification_id, "usr_a")
    service.release(connection, record.clarification_id, "usr_a", token)
    service.claim(connection, record.clarification_id, "usr_a")
    assert service.release(connection, record.clarification_id, "usr_a", token) is False
    with pytest.raises(ClarificationConflict):
        service.claim(connection, record.clarification_id, "usr_a")


def test_release_after_complete_does_not_revive(connection: Conn) -> None:
    record = make(connection)
    _, token = service.claim(connection, record.clarification_id, "usr_a")
    service.complete(connection, record.clarification_id, "usr_a", token)
    assert service.release(connection, record.clarification_id, "usr_a", token) is False
    with pytest.raises(ClarificationNotFound):
        service.claim(connection, record.clarification_id, "usr_a")


def test_complete_without_lock_fails(connection: Conn) -> None:
    record = make(connection)
    with pytest.raises(ClarificationNotFound):
        service.complete(connection, record.clarification_id, "usr_a", "token-la")


def test_reissue_ends_old_code_and_issues_new(connection: Conn) -> None:
    record = make(connection)
    _, token = service.claim(connection, record.clarification_id, "usr_a")
    new = service.reissue(
        connection,
        record.clarification_id,
        "usr_a",
        token,
        question="Điều kiện tốt nghiệp?\nkhóa 2022",
        session_id="ses_1",
    )
    assert new.clarification_id != record.clarification_id
    assert new.locked_at is None
    with pytest.raises(ClarificationNotFound):
        service.claim(connection, record.clarification_id, "usr_a")
    claimed, _ = service.claim(connection, new.clarification_id, "usr_a")
    assert claimed.question.endswith("khóa 2022")


def test_reissue_requires_holding_the_lock(connection: Conn) -> None:
    record = make(connection)
    with pytest.raises(ClarificationNotFound):
        service.reissue(connection, record.clarification_id, "usr_a", "token-la", question="x")
    count = connection.execute("SELECT count(*) FROM chat_clarifications").fetchone()
    assert count == (1,)


def test_cleanup_removes_expired_and_consumed_only(connection: Conn) -> None:
    live = make(connection)
    expired = make(connection)
    consumed = make(connection)
    connection.execute(
        "UPDATE chat_clarifications SET expires_at = now() - interval '1 minute' "
        "WHERE clarification_id = %s",
        (expired.clarification_id,),
    )
    _, token = service.claim(connection, consumed.clarification_id, "usr_a")
    service.complete(connection, consumed.clarification_id, "usr_a", token)
    assert service.cleanup_expired(connection) == 2
    rows = connection.execute("SELECT clarification_id FROM chat_clarifications").fetchall()
    assert rows == [(live.clarification_id,)]


def test_account_delete_cascades(connection: Conn) -> None:
    make(connection, user_id="usr_b")
    connection.execute("DELETE FROM accounts WHERE user_id = 'usr_b'")
    assert connection.execute("SELECT count(*) FROM chat_clarifications").fetchone() == (0,)


def test_lock_columns_must_be_set_together(connection: Conn) -> None:
    record = make(connection)
    with pytest.raises(psycopg.errors.CheckViolation):
        connection.execute(
            "UPDATE chat_clarifications SET locked_at = now() WHERE clarification_id = %s",
            (record.clarification_id,),
        )
