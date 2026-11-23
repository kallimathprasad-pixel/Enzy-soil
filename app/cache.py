"""
EnzySoil AI — High-Performance Asynchronous Multi-Level Cache
Provides in-memory TTL/LRU caching and request coalescing (single-flight)
for external biological database queries to prevent rate-limiting and accelerate multi-user throughput.
"""

from __future__ import annotations
import asyncio
import time
from typing import Dict, Any, Optional, Callable, Awaitable
from collections import OrderedDict
import logging

logger = logging.getLogger("enzysoil.cache")

class AsyncCache:
    """Thread-safe asynchronous TTL/LRU cache with single-flight request coalescing."""

    def __init__(self, max_size: int = 1000, default_ttl_seconds: float = 3600.0):
        self.max_size = max_size
        self.default_ttl = default_ttl_seconds
        self._cache: OrderedDict[str, Dict[str, Any]] = OrderedDict()
        self._inflight: Dict[str, asyncio.Future] = {}
        self._lock = asyncio.Lock()
        
        # Telemetry metrics
        self.hits: int = 0
        self.misses: int = 0
        self.coalesced_hits: int = 0
        self.evictions: int = 0

    async def get_or_set(
        self,
        key: str,
        coro_func: Callable[[], Awaitable[Any]],
        ttl: Optional[float] = None
    ) -> Any:
        """
        Retrieves a value from cache or executes coro_func with single-flight request coalescing.
        Concurrent callers for the same key await the single inflight task.
        """
        now = time.time()
        ttl = ttl if ttl is not None else self.default_ttl

        # 1. Fast Path: Check existing cache
        async with self._lock:
            if key in self._cache:
                entry = self._cache[key]
                if now < entry["expires_at"]:
                    self.hits += 1
                    self._cache.move_to_end(key)
                    return entry["value"]
                else:
                    # Expired
                    del self._cache[key]

            # 2. Check if identical request is currently inflight
            if key in self._inflight:
                future = self._inflight[key]
                self.coalesced_hits += 1
                # Wait outside the lock
                is_coalesced = True
            else:
                loop = asyncio.get_running_loop()
                future = loop.create_future()
                self._inflight[key] = future
                self.misses += 1
                is_coalesced = False

        if is_coalesced:
            return await future

        # 3. Caller is the primary executor: run the coroutine
        try:
            val = await coro_func()
            async with self._lock:
                # Store in LRU
                if len(self._cache) >= self.max_size:
                    self._cache.popitem(last=False)
                    self.evictions += 1
                self._cache[key] = {
                    "value": val,
                    "created_at": now,
                    "expires_at": now + ttl
                }
                if not future.done():
                    future.set_result(val)
            return val
        except Exception as exc:
            async with self._lock:
                if not future.done():
                    future.set_exception(exc)
                    try:
                        future.exception()
                    except Exception:
                        pass
            raise
        finally:
            async with self._lock:
                self._inflight.pop(key, None)

    async def clear(self):
        """Clears all cached entries and metrics."""
        async with self._lock:
            self._cache.clear()
            self._inflight.clear()
            self.hits = 0
            self.misses = 0
            self.coalesced_hits = 0
            self.evictions = 0

    def get_stats(self) -> Dict[str, Any]:
        """Returns live cache efficiency metrics."""
        total_requests = self.hits + self.misses + self.coalesced_hits
        hit_ratio = round((self.hits + self.coalesced_hits) / max(1, total_requests) * 100, 2)
        return {
            "current_size": len(self._cache),
            "max_size": self.max_size,
            "hits": self.hits,
            "misses": self.misses,
            "coalesced_hits": self.coalesced_hits,
            "total_requests": total_requests,
            "hit_ratio_percent": hit_ratio,
            "evictions": self.evictions
        }

# Global database query cache instance
db_cache = AsyncCache(max_size=2000, default_ttl_seconds=7200.0)

