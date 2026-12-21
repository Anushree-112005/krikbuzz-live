"""Sliding-window in-memory rate limiter (5 messages per 10 seconds per user)."""

from __future__ import annotations

import asyncio
import math
import time
from collections import defaultdict, deque


class SlidingWindowRateLimiter:
    def __init__(self, max_requests: int = 5, window_seconds: float = 10.0) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()

    async def check_and_record(self, key: str) -> tuple[bool, int, int]:
        """Return (allowed, retry_after_seconds, remaining_quota)."""
        now = time.monotonic()
        cutoff = now - self.window_seconds

        async with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self.max_requests:
                retry_after = max(1, math.ceil(self.window_seconds - (now - bucket[0])))
                return (False, retry_after, 0)

            bucket.append(now)
            remaining = max(0, self.max_requests - len(bucket))
            return (True, 0, remaining)

    async def reset(self) -> None:
        async with self._lock:
            self._hits.clear()


chat_rate_limiter = SlidingWindowRateLimiter(max_requests=5, window_seconds=10.0)
