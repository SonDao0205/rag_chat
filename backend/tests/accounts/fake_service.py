"""Service giả cho test router: cùng chữ ký AccountsService, không chạm DB.

Dữ liệu trả về bám đúng fixture contracts/auth/users_*.json để test router
so khớp được nguyên văn phản hồi đã duyệt.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.accounts.models import Account, Role, Status
from app.accounts.schemas import (
    ImportErrorOut,
    ImportRowOut,
    ImportSummaryOut,
    UserCreateRequest,
    UserUpdateRequest,
)
from app.accounts.service import ImportResult, ResetResult, UpdateResult

FIXED_TIME = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)


def make_account(
    user_id: str = "usr_example_01",
    email: str = "sinhvien.mau@example.com",
    full_name: str = "Nguyễn Văn Mẫu",
    role: Role = Role.STUDENT,
    cohort: str | None = "K2022",
    status: Status = Status.ACTIVE,
    is_change_pass: bool = True,
) -> Account:
    return Account(
        user_id=user_id,
        email=email,
        full_name=full_name,
        role=role,
        cohort=cohort,
        status=status,
        is_change_pass=is_change_pass,
        password_hash="hash::khong-lo",
        created_at=FIXED_TIME,
        updated_at=FIXED_TIME,
    )


def fixture_accounts() -> list[Account]:
    """Ba tài khoản mẫu của auth.users_list."""
    return [
        make_account(),
        make_account(
            user_id="usr_example_02",
            email="giangvien.mau@example.com",
            full_name="Trần Thị Mẫu",
            role=Role.LECTURER,
            cohort=None,
            is_change_pass=False,
        ),
        make_account(
            user_id="usr_example_03",
            email="quantri.mau@example.com",
            full_name="Lê Văn Mẫu",
            role=Role.ADMIN,
            cohort=None,
            status=Status.LOCKED,
        ),
    ]


def fixture_import_result() -> ImportResult:
    """Kết quả nhập lô mẫu của auth.users_import."""
    return ImportResult(
        rows=[
            ImportRowOut(
                row=2,
                status="created",
                email="sv.moi.01@example.com",
                user_id="usr_example_04",
                temporary_password="TamMau01#k",
            ),
            ImportRowOut(
                row=3,
                status="duplicate",
                email="sinhvien.mau@example.com",
                user_id="usr_example_01",
                error=ImportErrorOut(code="duplicate_account", message="Tài khoản đã tồn tại."),
            ),
            ImportRowOut(
                row=4,
                status="error",
                email="",
                error=ImportErrorOut(code="invalid_row", message="Thiếu email."),
            ),
        ],
        summary=ImportSummaryOut(total=3, created=1, duplicate=1, errors=1),
    )


class FakeAccountsService:
    """Trả dữ liệu định sẵn và ghi lại tham số nhận được."""

    def __init__(self) -> None:
        self.accounts = fixture_accounts()
        self.created: list[UserCreateRequest] = []
        self.updated: list[tuple[str, UserUpdateRequest]] = []
        self.reset: list[tuple[str, str]] = []
        self.imported: list[bytes] = []
        self.import_result = fixture_import_result()
        self.create_error: Exception | None = None
        self.update_error: Exception | None = None
        self.reset_error: Exception | None = None
        self.import_error: Exception | None = None

    def list_accounts(self, connection: Any) -> list[Account]:
        return list(self.accounts)

    def create_account(
        self,
        connection: Any,
        *,
        actor_user_id: str | None,
        request_id: str | None,
        payload: UserCreateRequest,
    ) -> Account:
        self.created.append(payload)
        if self.create_error is not None:
            raise self.create_error
        return make_account(
            user_id="usr_example_02",
            email=payload.email,
            full_name=payload.full_name,
            role=Role(payload.role),
            cohort=payload.cohort,
            is_change_pass=False,
        )

    def update_account(
        self,
        connection: Any,
        *,
        actor_user_id: str | None,
        request_id: str | None,
        user_id: str,
        payload: UserUpdateRequest,
    ) -> UpdateResult:
        self.updated.append((user_id, payload))
        if self.update_error is not None:
            raise self.update_error
        if payload.status == "locked":
            return UpdateResult(
                account=make_account(user_id=user_id, cohort="K2024", status=Status.LOCKED),
                revoked_sessions=2,
                locked=True,
                unlocked=False,
                role_changed=False,
            )
        if payload.status == "active":
            return UpdateResult(
                account=make_account(user_id=user_id, cohort="K2024", status=Status.ACTIVE),
                revoked_sessions=0,
                locked=False,
                unlocked=True,
                role_changed=False,
            )
        if payload.role == "lecturer":
            return UpdateResult(
                account=make_account(user_id=user_id, role=Role.LECTURER, cohort="K2024"),
                revoked_sessions=1,
                locked=False,
                unlocked=False,
                role_changed=True,
            )
        return UpdateResult(
            account=make_account(user_id=user_id, cohort="K2024"),
            revoked_sessions=0,
            locked=False,
            unlocked=False,
            role_changed=False,
        )

    def reset_password(
        self,
        connection: Any,
        *,
        actor_user_id: str | None,
        request_id: str | None,
        user_id: str,
        temporary_password: str,
    ) -> ResetResult:
        self.reset.append((user_id, temporary_password))
        if self.reset_error is not None:
            raise self.reset_error
        return ResetResult(
            account=make_account(user_id=user_id, is_change_pass=False), revoked_sessions=2
        )

    def import_accounts(
        self,
        connection: Any,
        *,
        actor_user_id: str | None,
        request_id: str | None,
        content: bytes,
    ) -> ImportResult:
        self.imported.append(content)
        if self.import_error is not None:
            raise self.import_error
        return self.import_result
