"""Cấp tài khoản admin đầu tiên từ máy local.

Không có endpoint đăng ký và không có mật khẩu mặc định trong repo. Người
vận hành chạy lệnh dưới đây trên máy có quyền ghi database, tự nhập mật
khẩu tạm tại chỗ (không hiện trên màn hình, không nằm trong lịch sử shell)
hoặc truyền qua biến môi trường APP_BOOTSTRAP_PASSWORD khi chạy tự động.

    cd backend
    python -m app.accounts.bootstrap --email admin@example.com --full-name "Quản trị"

Đọc DSN từ DATABASE_URL trong môi trường hoặc backend/.env như các lệnh
khác của dự án. Tài khoản tạo ra có is_change_pass=false nên lần đăng nhập
đầu bắt buộc đổi mật khẩu. Không ghi mật khẩu hay hash ra log.
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys

import psycopg

from app.accounts.models import Role
from app.accounts.passwords import (
    BcryptPasswordHasher,
    InvalidPassword,
    PasswordHasherUnavailable,
    validate_password_policy,
)
from app.accounts.repository import AccountRepository, DuplicateEmail, NewAccount
from app.core.config import ConfigError, load_settings

PASSWORD_ENV = "APP_BOOTSTRAP_PASSWORD"


def prompt_password() -> str:
    password = os.environ.get(PASSWORD_ENV, "")
    if password:
        return password
    first = getpass.getpass("Mật khẩu tạm cho admin đầu tiên: ")
    second = getpass.getpass("Nhập lại mật khẩu tạm: ")
    if first != second:
        raise InvalidPassword("Hai lần nhập mật khẩu không khớp.")
    return first


def create_first_admin(
    database_url: str,
    *,
    email: str,
    full_name: str,
    temporary_password: str,
) -> str:
    """Tạo một tài khoản admin và trả về user_id. Không cập nhật tài khoản có sẵn."""
    validate_password_policy(temporary_password)
    password_hash = BcryptPasswordHasher().hash(temporary_password)
    with psycopg.connect(database_url) as connection:
        repository = AccountRepository(connection)
        with connection.transaction():
            account = repository.create(
                NewAccount(
                    user_id=repository.next_user_id(),
                    email=email,
                    full_name=full_name,
                    role=Role.ADMIN,
                    cohort=None,
                    password_hash=password_hash,
                )
            )
            repository.write_audit(
                actor_user_id=None,
                action="user_bootstrap_admin",
                result="success",
                target_user_id=account.user_id,
                target_email=account.email,
                detail={"source": "local_cli"},
            )
    return account.user_id


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Tạo tài khoản admin đầu tiên bằng mật khẩu tạm nhập tại chỗ."
    )
    parser.add_argument("--email", required=True)
    parser.add_argument("--full-name", required=True)
    args = parser.parse_args(argv)
    try:
        database_url = load_settings().database_url
        user_id = create_first_admin(
            database_url,
            email=args.email.strip().lower(),
            full_name=args.full_name.strip(),
            temporary_password=prompt_password(),
        )
    except (ConfigError, InvalidPassword, DuplicateEmail, PasswordHasherUnavailable) as exc:
        print(f"Không tạo được admin đầu tiên: {exc}", file=sys.stderr)
        return 1
    except psycopg.Error as exc:
        print(f"Lỗi database: {exc}", file=sys.stderr)
        return 1
    print(f"Đã tạo admin {args.email.strip().lower()} với user_id {user_id}.")
    print("Đăng nhập và đổi mật khẩu tạm ngay trong lần đầu.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
