"""Chuẩn hóa đường dẫn /uploads/ và chặn thoát khỏi thư mục uploads."""

from __future__ import annotations

from pathlib import Path


def normalize_relative_path(raw: str) -> str | None:
    """Trả đường dẫn POSIX tương đối hợp lệ, hoặc None nếu không an toàn.

    Từ chối đường dẫn rỗng, tuyệt đối, có ký tự NUL hoặc dấu gạch chéo
    ngược, và mọi đoạn rỗng, "." hay "..". Không giải mã thêm lần nữa vì
    ASGI đã giải mã phần trăm.
    """
    if not raw or "\x00" in raw or "\\" in raw or raw.startswith("/"):
        return None
    segments = raw.split("/")
    if any(segment in ("", ".", "..") for segment in segments):
        return None
    return "/".join(segments)


def resolve_inside(uploads_dir: Path, relative_path: str) -> Path | None:
    """Trả đường dẫn tệp thật nếu nằm dưới uploads_dir và không qua symlink.

    Đường dẫn đã giải symlink phải bằng đúng root + relative_path. Điều đó
    chặn cả liên kết trỏ ra ngoài lẫn liên kết trỏ sang tệp khác trong
    uploads/ vốn thuộc quyền đọc khác.
    """
    root = uploads_dir.resolve()
    expected = root.joinpath(*relative_path.split("/"))
    try:
        resolved = expected.resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if resolved != expected or not resolved.is_relative_to(root) or not resolved.is_file():
        return None
    return resolved
