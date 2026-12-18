"""Cookie phiên cho đường dẫn /uploads/.

Cookie uploads_session chỉ gửi kèm yêu cầu dưới /uploads/, HttpOnly,
SameSite=Lax và thêm Secure khi chạy HTTPS. P2-F dùng lại các hàm này.
"""

from __future__ import annotations

from typing import Final

from fastapi import Response

SESSION_COOKIE_NAME: Final = "uploads_session"
SESSION_COOKIE_PATH: Final = "/uploads/"


def set_session_cookie(
    response: Response,
    token: str,
    *,
    secure: bool,
    max_age: int | None = None,
) -> None:
    """Gắn cookie phiên uploads_session vào phản hồi."""
    response.set_cookie(
        SESSION_COOKIE_NAME,
        token,
        max_age=max_age,
        path=SESSION_COOKIE_PATH,
        httponly=True,
        secure=secure,
        samesite="lax",
    )


def clear_session_cookie(response: Response, *, secure: bool) -> None:
    """Xóa cookie phiên uploads_session bằng Max-Age=0."""
    response.delete_cookie(
        SESSION_COOKIE_NAME,
        path=SESSION_COOKIE_PATH,
        httponly=True,
        secure=secure,
        samesite="lax",
    )
