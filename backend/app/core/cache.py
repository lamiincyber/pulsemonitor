"""Small key/value cache backed by Redis, used for the public status page.

The public page needs no login, so it is the cheapest endpoint for an anonymous
client to hammer. Caching the rendered page for a few seconds turns repeated
hits into one Redis GET. Like the rate limiter, the cache fails open: if Redis
is unreachable the page is simply computed every time.
"""

import logging
import threading
import time
from typing import Protocol

import redis

from app.core.config import get_settings

logger = logging.getLogger("pulsemonitor.cache")


class Cache(Protocol):
    def get(self, key: str) -> str | None: ...

    def set(self, key: str, value: str, ttl_seconds: int) -> None: ...

    def delete(self, key: str) -> None: ...


class RedisCache:
    def __init__(self, client: redis.Redis) -> None:
        self.client = client

    def get(self, key: str) -> str | None:
        try:
            value = self.client.get(key)
        except redis.RedisError:
            logger.warning("Cache unavailable (get)", exc_info=True)
            return None
        return value.decode() if isinstance(value, bytes) else value

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        try:
            self.client.set(key, value, ex=ttl_seconds)
        except redis.RedisError:
            logger.warning("Cache unavailable (set)", exc_info=True)

    def delete(self, key: str) -> None:
        try:
            self.client.delete(key)
        except redis.RedisError:
            logger.warning("Cache unavailable (delete)", exc_info=True)


class InMemoryCache:
    """Process-local cache used in tests."""

    def __init__(self) -> None:
        self._items: dict[str, tuple[str, float]] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> str | None:
        with self._lock:
            item = self._items.get(key)
            if item is None or item[1] <= time.monotonic():
                self._items.pop(key, None)
                return None
            return item[0]

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        with self._lock:
            self._items[key] = (value, time.monotonic() + ttl_seconds)

    def delete(self, key: str) -> None:
        with self._lock:
            self._items.pop(key, None)


_cache: Cache | None = None


def get_cache() -> Cache:
    global _cache
    if _cache is None:
        settings = get_settings()
        if settings.environment == "test":
            _cache = InMemoryCache()
        else:
            _cache = RedisCache(redis.Redis.from_url(settings.redis_url))
    return _cache


def public_status_key(slug: str) -> str:
    return f"pulse:public-status:{slug.lower()}"


def invalidate_public_status(slug: str | None) -> None:
    """Drop a cached public page right away (privacy: a service made private must vanish)."""
    if slug:
        get_cache().delete(public_status_key(slug))
