from __future__ import annotations

import asyncio
from typing import Any, Callable, Coroutine, List

from .config import CFG


class AsyncRunner:
    """Rate-limited async executor for VLM calls."""

    def __init__(self, max_concurrency: int = CFG.max_concurrency):
        self._sem = asyncio.Semaphore(max_concurrency)

    async def run(self, coro: Coroutine) -> Any:
        async with self._sem:
            return await coro

    async def gather(self, coros: List[Coroutine]) -> List[Any]:
        tasks = [self.run(c) for c in coros]
        return await asyncio.gather(*tasks)
