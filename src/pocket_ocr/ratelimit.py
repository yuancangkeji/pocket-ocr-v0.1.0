"""A tiny in-process sliding-window rate limiter."""

from __future__ import annotations

import math
from collections import deque
from threading import Lock
from time import monotonic
from typing import Deque, Dict, Tuple


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: float = 60.0, max_keys: int = 4096) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self.max_keys = max_keys
        self._hits: Dict[str, Deque[float]] = {}
        self._lock = Lock()

    def hit(self, key: str) -> Tuple[bool, int]:
        if self.limit <= 0:
            return True, 0

        now = monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._hits.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.limit:
                retry_after = max(1, math.ceil(self.window_seconds - (now - bucket[0])))
                return False, retry_after
            bucket.append(now)
            if len(self._hits) > self.max_keys:
                stale = [
                    item
                    for item, values in self._hits.items()
                    if not values or values[-1] <= cutoff
                ]
                for item in stale:
                    self._hits.pop(item, None)
        return True, 0
