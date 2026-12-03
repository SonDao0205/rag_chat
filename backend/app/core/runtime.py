"""Thread pool có giới hạn cho tác vụ đồng bộ tốn thời gian.

Pool tạo một lần trong lifespan với kích thước THREAD_POOL_SIZE.
run_sync chạy hàm đồng bộ trong pool đó để không chặn event loop.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import Any

from fastapi import Request


def create_thread_pool(size: int) -> ThreadPoolExecutor:
    return ThreadPoolExecutor(max_workers=size, thread_name_prefix="app-sync")


async def run_sync[T](request: Request, func: Callable[..., T], /, *args: Any, **kwargs: Any) -> T:
    """Chạy func đồng bộ trong thread pool của app và trả kết quả."""
    executor: ThreadPoolExecutor = request.app.state.thread_pool
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(executor, partial(func, *args, **kwargs))
