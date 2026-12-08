"""Test service tài khoản: cấp, sửa, khóa, đặt lại và nhập lô."""

from __future__ import annotations

import psycopg
import pytest

from app.accounts.repository import AccountRepository
from app.accounts.schemas import UserCreateRequest, UserUpdateRequest
from app.accounts.service import (
    AccountsService,
    AccountValidationError,
    EmailAlreadyExists,
    _parse_csv,
)
from tests.accounts.fakes import FakeHasher, FakeSessionRevoker

VALID_PASSWORD = "MatKhauTamMau#01"


def create_payload(
    email: str = "sv.moi@example.com",
    role: str = "student",
    cohort: str | None = "K2023",
) -> UserCreateRequest:
    return UserCreateRequest.model_validate(
        {
            "email": email,
            "full_name": "Phạm Văn Mẫu",
            "role": role,
            "cohort": cohort,
            "temporary_password": VALID_PASSWORD,
        }
    )


def make_service(sessions: FakeSessionRevoker) -> AccountsService:
    return AccountsService(FakeHasher(), sessions)


def test_create_normalizes_email_and_hash(accounts_dsn: str, sessions: FakeSessionRevoker) -> None:
    service = make_service(sessions)
    with psycopg.connect(accounts_dsn) as connection:
        account = service.create_account(
            connection,
            actor_user_id=None,
            request_id="req_example",
            payload=create_payload(email="  SV.Moi@Example.COM "),
        )
        audit = connection.execute(
            "SELECT action, result FROM admin_audit_log WHERE target_user_id = %s",
            (account.user_id,),
        ).fetchall()
    assert account.email == "sv.moi@example.com"
    assert account.role.value == "student"
    assert account.cohort == "K2023"
    assert account.password_hash == f"hash::{VALID_PASSWORD}"
    assert account.is_change_pass is False
    assert audit == [("user_create", "success")]


def test_create_duplicate_email_conflict(accounts_dsn: str, sessions: FakeSessionRevoker) -> None:
    service = make_service(sessions)
    with psycopg.connect(accounts_dsn) as connection:
        service.create_account(
            connection, actor_user_id=None, request_id=None, payload=create_payload()
        )
        with pytest.raises(EmailAlreadyExists):
            service.create_account(
                connection, actor_user_id=None, request_id=None, payload=create_payload()
            )
        results = connection.execute(
            "SELECT result FROM admin_audit_log WHERE action = 'user_create' ORDER BY log_id"
        ).fetchall()
    assert [row[0] for row in results] == ["success", "email_exists"]


def test_create_rejects_short_password(accounts_dsn: str, sessions: FakeSessionRevoker) -> None:
    service = make_service(sessions)
    payload = UserCreateRequest.model_validate(
        {
            "email": "sv.moi@example.com",
            "full_name": "Phạm Văn Mẫu",
            "role": "student",
            "temporary_password": "ngan",
        }
    )
    with psycopg.connect(accounts_dsn) as connection:
        with pytest.raises(AccountValidationError):
            service.create_account(connection, actor_user_id=None, request_id=None, payload=payload)


def test_lock_revokes_sessions_and_audits(accounts_dsn: str, sessions: FakeSessionRevoker) -> None:
    service = make_service(sessions)
    with psycopg.connect(accounts_dsn) as connection:
        account = service.create_account(
            connection, actor_user_id=None, request_id=None, payload=create_payload()
        )
        result = service.update_account(
            connection,
            actor_user_id="usr_admin",
            request_id="req_example",
            user_id=account.user_id,
            payload=UserUpdateRequest.model_validate({"status": "locked"}),
        )
        actions = connection.execute(
            "SELECT action FROM admin_audit_log ORDER BY log_id"
        ).fetchall()
    assert result.locked is True
    assert result.revoked_sessions == 2
    assert sessions.calls == [account.user_id]
    assert result.account.status.value == "locked"
    assert ("user_lock",) in actions


def test_unlock_does_not_revoke(accounts_dsn: str, sessions: FakeSessionRevoker) -> None:
    service = make_service(sessions)
    with psycopg.connect(accounts_dsn) as connection:
        account = service.create_account(
            connection, actor_user_id=None, request_id=None, payload=create_payload()
        )
        service.update_account(
            connection,
            actor_user_id=None,
            request_id=None,
            user_id=account.user_id,
            payload=UserUpdateRequest.model_validate({"status": "locked"}),
        )
        sessions.calls.clear()
        result = service.update_account(
            connection,
            actor_user_id=None,
            request_id=None,
            user_id=account.user_id,
            payload=UserUpdateRequest.model_validate({"status": "active"}),
        )
    assert result.unlocked is True
    assert result.revoked_sessions == 0
    assert sessions.calls == []
    assert "revoked_sessions" not in result.to_public_dict()


def test_role_change_revokes_sessions(accounts_dsn: str, sessions: FakeSessionRevoker) -> None:
    service = make_service(sessions)
    with psycopg.connect(accounts_dsn) as connection:
        account = service.create_account(
            connection, actor_user_id=None, request_id=None, payload=create_payload()
        )
        result = service.update_account(
            connection,
            actor_user_id=None,
            request_id=None,
            user_id=account.user_id,
            payload=UserUpdateRequest.model_validate({"role": "lecturer"}),
        )
    assert result.role_changed is True
    assert result.revoked_sessions == 2
    assert result.to_public_dict()["revoked_sessions"] == 2


def test_update_clears_cohort(accounts_dsn: str, sessions: FakeSessionRevoker) -> None:
    service = make_service(sessions)
    with psycopg.connect(accounts_dsn) as connection:
        account = service.create_account(
            connection, actor_user_id=None, request_id=None, payload=create_payload()
        )
        result = service.update_account(
            connection,
            actor_user_id=None,
            request_id=None,
            user_id=account.user_id,
            payload=UserUpdateRequest.model_validate({"cohort": None, "full_name": "Tên Mới"}),
        )
    assert result.account.cohort is None
    assert result.account.full_name == "Tên Mới"
    assert result.revoked_sessions == 0


def test_update_rejects_empty_payload(accounts_dsn: str, sessions: FakeSessionRevoker) -> None:
    service = make_service(sessions)
    with psycopg.connect(accounts_dsn) as connection:
        account = service.create_account(
            connection, actor_user_id=None, request_id=None, payload=create_payload()
        )
        with pytest.raises(AccountValidationError):
            service.update_account(
                connection,
                actor_user_id=None,
                request_id=None,
                user_id=account.user_id,
                payload=UserUpdateRequest.model_validate({}),
            )


def test_reset_password_sets_temp_flag_and_revokes(
    accounts_dsn: str, sessions: FakeSessionRevoker
) -> None:
    service = make_service(sessions)
    with psycopg.connect(accounts_dsn) as connection:
        account = service.create_account(
            connection, actor_user_id=None, request_id=None, payload=create_payload()
        )
        with connection.transaction():
            AccountRepository(connection).set_change_pass(account.user_id, True)
        result = service.reset_password(
            connection,
            actor_user_id="usr_admin",
            request_id=None,
            user_id=account.user_id,
            temporary_password="MatKhauTamMoi#02",
        )
    assert result.revoked_sessions == 2
    assert result.account.is_change_pass is False
    assert result.account.password_hash == "hash::MatKhauTamMoi#02"


def test_reset_password_rejects_weak_password(
    accounts_dsn: str, sessions: FakeSessionRevoker
) -> None:
    service = make_service(sessions)
    with psycopg.connect(accounts_dsn) as connection:
        account = service.create_account(
            connection, actor_user_id=None, request_id=None, payload=create_payload()
        )
        with pytest.raises(AccountValidationError):
            service.reset_password(
                connection,
                actor_user_id=None,
                request_id=None,
                user_id=account.user_id,
                temporary_password="ngan",
            )


def test_import_mixed_rows(accounts_dsn: str, sessions: FakeSessionRevoker) -> None:
    service = make_service(sessions)
    content = (
        "email,full_name,role,cohort\n"
        "sv.moi.01@example.com,Nguyễn Văn Mẫu,student,K2023\n"
        "sinhvien.mau@example.com,Trần Thị Mẫu,student,K2022\n"
        ",Thiếu Email,student,K2023\n"
        "giangvien.moi@example.com,Lê Văn Mẫu,lecturer,\n"
    ).encode()
    with psycopg.connect(accounts_dsn) as connection:
        service.create_account(
            connection,
            actor_user_id=None,
            request_id=None,
            payload=create_payload(email="sinhvien.mau@example.com"),
        )
        result = service.import_accounts(
            connection, actor_user_id="usr_admin", request_id=None, content=content
        )
        total_accounts = connection.execute("SELECT count(*) FROM accounts").fetchone()
    assert result.summary.total == 4
    assert result.summary.created == 2
    assert result.summary.duplicate == 1
    assert result.summary.errors == 1
    statuses = [row.status for row in result.rows]
    assert statuses == ["created", "duplicate", "error", "created"]
    assert result.rows[0].temporary_password is not None
    assert len(result.rows[0].temporary_password or "") == 12
    assert result.rows[1].error is not None and result.rows[1].error.code == "duplicate_account"
    assert result.rows[2].error is not None and result.rows[2].error.code == "invalid_row"
    assert result.rows[2].email == ""
    assert total_accounts is not None and total_accounts[0] == 3
    public = result.to_public_dict()
    created_row = public["results"][0]
    assert created_row["status"] == "created"
    assert "error" not in created_row
    assert "error" in public["results"][2]


def test_import_rejects_missing_columns(accounts_dsn: str, sessions: FakeSessionRevoker) -> None:
    with pytest.raises(AccountValidationError, match="Thiếu cột"):
        _parse_csv(b"email,full_name\nsv@example.com,Mau\n")


def test_import_rejects_empty_body(accounts_dsn: str, sessions: FakeSessionRevoker) -> None:
    with pytest.raises(AccountValidationError):
        _parse_csv(b"email,full_name,role,cohort\n")
