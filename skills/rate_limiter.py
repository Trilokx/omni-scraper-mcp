"""Adaptive rate limiting and exponential backoff for polite, bounded requests."""

from __future__ import annotations

import asyncio
import random
from collections import deque
from dataclasses import dataclass, field


@dataclass(slots=True)
class AdaptiveRateLimiter:
    """Bound request frequency with optional adaptive cooldown."""

    requests_per_second: float = 2.0
    burst: int = 3
    _history: deque[float] = field(default_factory=deque)
    _cooldown_until: float = 0.0
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    async def acquire(self) -> None:
        """Wait until the caller may issue the next request."""

        async with self._lock:
            loop = asyncio.get_running_loop()
            now = loop.time()
            if now < self._cooldown_until:
                await asyncio.sleep(self._cooldown_until - now)
                now = loop.time()
            interval = 1.0 / max(self.requests_per_second, 0.01)
            while len(self._history) >= max(self.burst, 1):
                oldest = self._history[0]
                wait_for = interval - (now - oldest)
                if wait_for <= 0:
                    self._history.popleft()
                    break
                await asyncio.sleep(wait_for)
                now = loop.time()
            self._history.append(now)

    async def penalize(self, seconds: float) -> None:
        """Temporarily reduce request frequency after a rate-limit response."""

        async with self._lock:
            self._cooldown_until = max(
                self._cooldown_until,
                asyncio.get_running_loop().time() + max(seconds, 0.0),
            )


@dataclass(slots=True)
class BackoffPolicy:
    """Exponential backoff with bounded jitter."""

    base_seconds: float = 0.5
    max_seconds: float = 20.0
    jitter_ratio: float = 0.2

    def delay(self, attempt: int) -> float:
        raw = min(self.max_seconds, self.base_seconds * (2**attempt))
        jitter = raw * self.jitter_ratio
        return max(0.0, raw + random.uniform(-jitter, jitter))