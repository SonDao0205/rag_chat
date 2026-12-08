"""Repository accounts trên schema riêng của worker."""

from __future__ import annotations

import psycopg
import pytest

from app.accounts.models import AccountCounts, Role, Status
from app.accounts.repository import (
    AccountChanges,
    AccountNotFound,
    AccountRepository,
    DuplicateEmail,
    NewAccount,
)


def new_account(email: str = "sinhvien.mau@example.com", role: Role = Role.STUDENT) -> NewAccount:
    return NewAccount(
        user_id="usr_example_01",
        email=email,
        full_name="Nguyễn Văn Mẫu",
        role=role,
        cohort="K2022",
        password_hash="hash::MatKhauTamMau#01",
    )


def test_create_and_find(accounts_dsn: str) -> None:
    with psycopg.connect(accounts_dsn) as connection:
        repository = AccountRepository(connection)
        created = repository.create(new_account())
        found_by_email = repository.find_by_email("sinhvien.mau@example.com")
        found_by_id = repository.find_by_id(created.user_id)
        missing = repository.find_by_email("khong.co@example.com")
    assert created.status is Status.ACTIVE
    assert created.is_change_pass is False
    assert created.cohort == "K2022"
    assert found_by_email is not None and found_by_email.user_id == created.user_id
    assert found_by_id is not None and found_by_id.email == created.email
    assert missing is None


def test_duplicate_email_rejected(accounts_dsn: str) -> None:
    with psycopg.connect(accounts_dsn) as connection:
        repository = AccountRepository(connection)
        repository.create(new_account())
        with pytest.raises(DuplicateEmail):
            repository.create(
                NewAccount(
                    user_id="usr_example_02",
                    email="sinhvien.mau@example.com",
                    full_name="Trần Thị Mẫu",
                    role=Role.LECTURER,
                    cohort=None,
                    password_hash="hash::khac",
                )
            )


def test_lock_and_update(accounts_dsn: str) -> None:
    with psycopg.connect(accounts_dsn) as connection:
        repository = AccountRepository(connection)
        created = repository.create(new_account())
        with connection.transaction():
            locked = repository.lock_by_id(created.user_id)
            assert locked is not None
            updated = repository.update_locked(
                locked,
                AccountChanges(
                    full_name="Trần Thị Mẫu",
                    role=Role.LECTURER,
                    cohort=None,
                    cohort_provided=True,
                    status=Status.LOCKED,
                ),
            )
    assert updated.full_name == "Trần Thị Mẫu"
    assert updated.role is Role.LECTURER
    assert updated.cohort is None
    assert updated.status is Status.LOCKED


def test_update_missing_row(accounts_dsn: str) -> None:
    with psycopg.connect(accounts_dsn) as connection:
        repository = AccountRepository(connection)
        repository.create(new_account())
        with pytest.raises(AccountNotFound):
            repository.set_password("usr_khong_ton_tai", "h", is_change_pass=False)


def test_set_password_and_change_flag(accounts_dsn: str) -> None:
    with psycopg.connect(accounts_dsn) as connection:
        repository = AccountRepository(connection)
        created = repository.create(new_account())
        reset = repository.set_password(created.user_id, "hash::moi", is_change_pass=False)
        changed = repository.set_change_pass(created.user_id, True)
    assert reset.password_hash == "hash::moi"
    assert reset.is_change_pass is False
    assert changed.is_change_pass is True


def test_counts_zero_filled(accounts_dsn: str) -> None:
    with psycopg.connect(accounts_dsn) as connection:
        repository = AccountRepository(connection)
        empty = repository.count_by_role_and_status()
        repository.create(new_account())
        repository.create(
            NewAccount(
                user_id="usr_example_02",
                email="quantri.mau@example.com",
                full_name="Lê Văn Mẫu",
                role=Role.ADMIN,
                cohort=None,
                password_hash="h",
            )
        )
        with connection.transaction():
            locked = repository.lock_by_id("usr_example_02")
            assert locked is not None
            repository.update_locked(locked, AccountChanges(status=Status.LOCKED))
        counts = repository.count_by_role_and_status()
    assert empty == AccountCounts(
        total=0,
        by_role={"student": 0, "lecturer": 0, "admin": 0},
        by_status={"active": 0, "locked": 0},
    )
    assert counts.total == 2
    assert counts.by_role == {"student": 1, "lecturer": 0, "admin": 1}
    assert counts.by_status == {"active": 1, "locked": 1}


def test_audit_log_written(accounts_dsn: str) -> None:
    with psycopg.connect(accounts_dsn) as connection:
        repository = AccountRepository(connection)
        created = repository.create(new_account())
        with connection.transaction():
            repository.write_audit(
                actor_user_id=None,
                action="user_create",
                result="success",
                target_user_id=created.user_id,
                target_email=created.email,
                request_id="req_example",
                detail={"role": "student"},
            )
        row = connection.execute(
            """
            SELECT action, result, target_email, request_id, detail
            FROM admin_audit_log
            WHERE target_user_id = %s
            """,
            (created.user_id,),
        ).fetchone()
    assert row == ("user_create", "success", created.email, "req_example", {"role": "student"})
