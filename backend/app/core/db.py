"""Kiểu dùng chung cho kết nối psycopg trong các module nghiệp vụ.

psycopg.Connection là kiểu generic theo kiểu dòng trả về. Backend dùng
tuple vị trí nên khai báo một lần ở đây để chữ ký hàm gọn và thống nhất.
"""

from __future__ import annotations

from typing import Any

from psycopg import Connection

type DbConnection = Connection[tuple[Any, ...]]
