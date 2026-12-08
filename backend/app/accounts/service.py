"""Nghiệp vụ tài khoản: cấp lẻ, nhập lô, sửa, khóa và đặt lại mật khẩu.

Controller chỉ kiểm tra đầu vào và ánh xạ phản hồi. Toàn bộ quyết định
nghiệp vụ nằm ở đây. Mỗi thao tác ghi chạy trong một giao dịch trên kết
nối của request: khóa hàng accounts trước, cập nhật tài khoản, thu hồi
phiên (qua SessionRevoker của P1-B), rồi ghi nhật ký quản trị. Thứ tự
khóa này thống nhất với P1-B để tránh deadlock.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from typing import Any

from psycopg import Connection

from app.accounts.models import Account, Role, Status, normalize_email
from app.accounts.passwords import (
    InvalidPassword,
    PasswordHasher,
    generate_temp_password,
    validate_password_policy,
)
from app.accounts.repository import (
    AccountChanges,
    AccountNotFound,
    AccountRepository,
    DuplicateEmail,
    NewAccount,
)
from app.accounts.schemas import (
    ImportErrorOut,
    ImportRowOut,
    ImportRowRequest,
    ImportSummaryOut,
    UserCreateRequest,
    UserUpdateRequest,
)
from app.accounts.sessions import SessionRevoker

CSV_REQUIRED_COLUMNS = ("email", "full_name", "role")
CSV_OPTIONAL_COLUMNS = ("cohort",)
CSV_MAX_BYTES = 2 * 1024 * 1024
CSV_MAX_ROWS = 1000


class AccountValidationError(Exception):
    """Đầu vào không hợp lệ ở mức nghiệp vụ (ánh xạ 422 invalid_input)."""


class EmailAlreadyExists(Exception):
    """Email đã thuộc một tài khoản khác (ánh xạ 409 email_exists)."""


@dataclass(frozen=True)
class UpdateResult:
    account: Account
    revoked_sessions: int
    locked: bool
    unlocked: bool
    role_changed: bool

    def to_public_dict(self) -> dict[str, object]:
        """Phản hồi PATCH /users/{user_id}.

        Chỉ có revoked_sessions khi thao tác thực sự thu hồi phiên, tức là khi
        khóa hoặc đổi role. Mở khóa chỉ trả hồ sơ, đúng ví dụ "unlocked".
        """
        payload: dict[str, object] = {}
        if self.locked or self.role_changed:
            payload["revoked_sessions"] = self.revoked_sessions
        payload["user"] = self.account.to_public_dict()
        return payload


@dataclass(frozen=True)
class ResetResult:
    account: Account
    revoked_sessions: int


@dataclass(frozen=True)
class ImportResult:
    rows: list[ImportRowOut]
    summary: ImportSummaryOut

    def to_public_dict(self) -> dict[str, object]:
        """Phản hồi POST /users/import theo auth.users_import.

        Bỏ khóa null để dòng created chỉ có temporary_password, dòng duplicate
        có user_id và error, dòng error có error.
        """
        return {
            "results": [row.model_dump(mode="json", exclude_none=True) for row in self.rows],
            "summary": self.summary.model_dump(mode="json"),
        }


class AccountsService:
    def __init__(self, hasher: PasswordHasher, sessions: SessionRevoker) -> None:
        self._hasher = hasher
        self._sessions = sessions

    def list_accounts(self, connection: Connection[Any]) -> list[Account]:
        return AccountRepository(connection).list_accounts()

    def create_account(
        self,
        connection: Connection[Any],
        *,
        actor_user_id: str | None,
        request_id: str | None,
        payload: UserCreateRequest,
    ) -> Account:
        password = payload.temporary_password
        try:
            validate_password_policy(password)
        except InvalidPassword as exc:
            raise AccountValidationError(str(exc)) from exc
        password_hash = self._hasher.hash(password)
        email = normalize_email(payload.email)
        repository = AccountRepository(connection)
        with connection.transaction():
            snapshot = repository.find_by_email(email)
        if snapshot is not None:
            with connection.transaction():
                repository.write_audit(
                    actor_user_id=actor_user_id,
                    action="user_create",
                    result="email_exists",
                    target_user_id=snapshot.user_id,
                    target_email=email,
                    request_id=request_id,
                )
            raise EmailAlreadyExists(email)
        try:
            with connection.transaction():
                account = repository.create(
                    NewAccount(
                        user_id=repository.next_user_id(),
                        email=email,
                        full_name=payload.full_name.strip(),
                        role=Role(payload.role),
                        cohort=_clean_optional(payload.cohort),
                        password_hash=password_hash,
                    )
                )
                repository.write_audit(
                    actor_user_id=actor_user_id,
                    action="user_create",
                    result="success",
                    target_user_id=account.user_id,
                    target_email=account.email,
                    request_id=request_id,
                    detail={"role": account.role.value},
                )
        except DuplicateEmail as exc:
            with connection.transaction():
                repository.write_audit(
                    actor_user_id=actor_user_id,
                    action="user_create",
                    result="email_exists",
                    target_email=email,
                    request_id=request_id,
                )
            raise EmailAlreadyExists(email) from exc
        return account

    def update_account(
        self,
        connection: Connection[Any],
        *,
        actor_user_id: str | None,
        request_id: str | None,
        user_id: str,
        payload: UserUpdateRequest,
    ) -> UpdateResult:
        provided = payload.model_fields_set
        if not provided:
            raise AccountValidationError("Không có trường nào để cập nhật.")
        if "role" in provided and payload.role is None:
            raise AccountValidationError("Role không được để trống.")
        if "status" in provided and payload.status is None:
            raise AccountValidationError("Trạng thái tài khoản không được để trống.")
        if "cohort" in provided and payload.cohort is not None and not payload.cohort.strip():
            raise AccountValidationError("Khóa tuyển sinh không được để trống.")
        if "full_name" in provided and not (payload.full_name or "").strip():
            raise AccountValidationError("Họ tên không được để trống.")

        with connection.transaction():
            repository = AccountRepository(connection)
            current = repository.lock_by_id(user_id)
            if current is None:
                raise AccountNotFound(user_id)

            new_role = Role(payload.role) if "role" in provided and payload.role else current.role
            new_status = (
                Status(payload.status)
                if "status" in provided and payload.status
                else current.status
            )
            changes = AccountChanges(
                full_name=payload.full_name if "full_name" in provided else None,
                role=new_role if "role" in provided else None,
                cohort=_clean_optional(payload.cohort),
                cohort_provided="cohort" in provided,
                status=new_status if "status" in provided else None,
            )
            updated = repository.update_locked(current, changes)

            newly_locked = updated.status == Status.LOCKED and current.status != Status.LOCKED
            newly_unlocked = updated.status == Status.ACTIVE and current.status == Status.LOCKED
            role_changed = updated.role != current.role

            # Phiên bị thu hồi khi khóa hoặc đổi role (hợp đồng users_update).
            revoked = (
                self._sessions.revoke_all(connection, user_id)
                if newly_locked or role_changed
                else 0
            )
            actions: list[str] = []
            if newly_locked:
                actions.append("user_lock")
            if role_changed:
                actions.append("user_role_change")
            if newly_unlocked:
                actions.append("user_unlock")
            if not actions:
                actions.append("user_update")

            for action in actions:
                repository.write_audit(
                    actor_user_id=actor_user_id,
                    action=action,
                    result="success",
                    target_user_id=user_id,
                    target_email=updated.email,
                    request_id=request_id,
                    detail={
                        "role": updated.role.value,
                        "status": updated.status.value,
                        "revoked_sessions": revoked,
                    },
                )
        return UpdateResult(
            account=updated,
            revoked_sessions=revoked,
            locked=newly_locked,
            unlocked=newly_unlocked,
            role_changed=role_changed,
        )

    def reset_password(
        self,
        connection: Connection[Any],
        *,
        actor_user_id: str | None,
        request_id: str | None,
        user_id: str,
        temporary_password: str,
    ) -> ResetResult:
        try:
            validate_password_policy(temporary_password)
        except InvalidPassword as exc:
            raise AccountValidationError(str(exc)) from exc
        password_hash = self._hasher.hash(temporary_password)
        with connection.transaction():
            repository = AccountRepository(connection)
            current = repository.lock_by_id(user_id)
            if current is None:
                raise AccountNotFound(user_id)
            revoked = self._sessions.revoke_all(connection, user_id)
            account = repository.set_password(user_id, password_hash, is_change_pass=False)
            repository.write_audit(
                actor_user_id=actor_user_id,
                action="user_password_reset",
                result="success",
                target_user_id=user_id,
                target_email=account.email,
                request_id=request_id,
                detail={"revoked_sessions": revoked},
            )
        return ResetResult(account=account, revoked_sessions=revoked)

    def import_accounts(
        self,
        connection: Connection[Any],
        *,
        actor_user_id: str | None,
        request_id: str | None,
        content: bytes,
    ) -> ImportResult:
        rows = _parse_csv(content)
        results: list[ImportRowOut] = []
        created = duplicate = errors = 0
        for row_number, record in rows:
            try:
                request = _row_to_request(record)
            except AccountValidationError as exc:
                errors += 1
                results.append(
                    ImportRowOut(
                        row=row_number,
                        status="error",
                        email=record.get("email", "").strip(),
                        error=ImportErrorOut(code="invalid_row", message=str(exc)),
                    )
                )
                continue
            try:
                account, temporary_password = self._create_import_row(
                    connection,
                    actor_user_id=actor_user_id,
                    request_id=request_id,
                    payload=request,
                )
            except EmailAlreadyExists:
                duplicate += 1
                # Đọc trong giao dịch riêng để không để lại giao dịch ngầm trên
                # kết nối; nếu không, các dòng sau sẽ chỉ nằm trong savepoint của
                # giao dịch ngầm đó và bị rollback khi trả kết nối về pool.
                with connection.transaction():
                    existing = AccountRepository(connection).find_by_email(request.email)
                results.append(
                    ImportRowOut(
                        row=row_number,
                        status="duplicate",
                        email=request.email,
                        user_id=None if existing is None else existing.user_id,
                        error=ImportErrorOut(
                            code="duplicate_account",
                            message="Tài khoản đã tồn tại.",
                        ),
                    )
                )
                continue
            created += 1
            results.append(
                ImportRowOut(
                    row=row_number,
                    status="created",
                    email=account.email,
                    user_id=account.user_id,
                    temporary_password=temporary_password,
                )
            )
        return ImportResult(
            rows=results,
            summary=ImportSummaryOut(
                total=len(results),
                created=created,
                duplicate=duplicate,
                errors=errors,
            ),
        )

    def _create_import_row(
        self,
        connection: Connection[Any],
        *,
        actor_user_id: str | None,
        request_id: str | None,
        payload: ImportRowRequest,
    ) -> tuple[Account, str]:
        temporary_password = generate_temp_password()
        password_hash = self._hasher.hash(temporary_password)
        repository = AccountRepository(connection)
        with connection.transaction():
            existing = repository.find_by_email(payload.email)
        if existing is not None:
            raise EmailAlreadyExists(payload.email)
        try:
            with connection.transaction():
                account = repository.create(
                    NewAccount(
                        user_id=repository.next_user_id(),
                        email=payload.email,
                        full_name=payload.full_name.strip(),
                        role=Role(payload.role),
                        cohort=_clean_optional(payload.cohort),
                        password_hash=password_hash,
                    )
                )
                repository.write_audit(
                    actor_user_id=actor_user_id,
                    action="user_import",
                    result="success",
                    target_user_id=account.user_id,
                    target_email=account.email,
                    request_id=request_id,
                    detail={"role": account.role.value},
                )
        except DuplicateEmail as exc:
            raise EmailAlreadyExists(payload.email) from exc
        return account, temporary_password


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _parse_csv(content: bytes) -> list[tuple[int, dict[str, str]]]:
    if len(content) > CSV_MAX_BYTES:
        raise AccountValidationError("Tệp nhập vượt giới hạn kích thước cho phép.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise AccountValidationError("Tệp nhập phải là CSV mã hóa UTF-8.") from exc
    reader = csv.DictReader(io.StringIO(text))
    header = [name.strip() for name in (reader.fieldnames or [])]
    missing = [name for name in CSV_REQUIRED_COLUMNS if name not in header]
    if missing:
        raise AccountValidationError("Thiếu cột bắt buộc: " + ", ".join(missing))
    unknown = [name for name in header if name not in CSV_REQUIRED_COLUMNS + CSV_OPTIONAL_COLUMNS]
    if unknown:
        raise AccountValidationError("Cột không hỗ trợ: " + ", ".join(unknown))
    reader.fieldnames = header
    rows: list[tuple[int, dict[str, str]]] = []
    for row_number, record in enumerate(reader, start=2):
        if len(rows) >= CSV_MAX_ROWS:
            raise AccountValidationError(f"Tệp nhập vượt {CSV_MAX_ROWS} dòng dữ liệu.")
        rows.append((row_number, {key: (value or "") for key, value in record.items() if key}))
    if not rows:
        raise AccountValidationError("Tệp nhập không có dòng dữ liệu nào.")
    return rows


def _row_to_request(record: dict[str, str]) -> ImportRowRequest:
    email = record.get("email", "").strip()
    full_name = record.get("full_name", "").strip()
    role = record.get("role", "").strip()
    cohort = record.get("cohort", "").strip() or None
    if not email:
        raise AccountValidationError("Thiếu email.")
    if not full_name:
        raise AccountValidationError("Thiếu họ tên.")
    if role not in {item.value for item in Role}:
        raise AccountValidationError("Role phải là student, lecturer hoặc admin.")
    try:
        return ImportRowRequest.model_validate(
            {
                "email": email,
                "full_name": full_name,
                "role": role,
                "cohort": cohort,
            }
        )
    except ValueError as exc:
        raise AccountValidationError("Dòng dữ liệu không hợp lệ.") from exc
