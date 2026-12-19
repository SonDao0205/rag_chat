"""Chạy tác vụ DB đồng bộ trong thread pool của ứng dụng."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from psycopg_pool import ConnectionPool

from app.core.db import DbConnection


class DbRunner:
    """Mở một kết nối pool cho mỗi lần gọi và chạy func trong thread pool.

    Giao dịch commit khi func trả về, rollback khi func ném lỗi.
    """

    def __init__(self, pool: ConnectionPool, executor: ThreadPoolExecutor) -> None:
        self._pool = pool
        self._executor = executor

    async def run[T](self, func: Callable[[DbConnection], T]) -> T:
        def runner() -> T:
            with self._pool.connection() as connection:
                return func(connection)

        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self._executor, runner)
