"""Tài khoản, cấp quyền và nhật ký quản trị (P1-A).

Module này sở hữu bảng accounts, repository và API /users. Nó không tự
đăng ký router hay tự thêm dependency: người ghép truyền dependency kiểm
tra admin của P1-B vào create_router() rồi đăng ký router qua
app/core/modules.py.
"""

from app.accounts.models import Account, Role, Status
from app.accounts.public import (
    count_accounts_by_role_and_status,
    find_account_by_email,
    find_account_by_id,
    normalize_email,
    role_meets,
)

__all__ = [
    "Account",
    "Role",
    "Status",
    "count_accounts_by_role_and_status",
    "find_account_by_email",
    "find_account_by_id",
    "normalize_email",
    "role_meets",
]
