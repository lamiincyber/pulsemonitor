"""Fixed-window rate limiting backed by Redis (shared across API replicas).

Used on authentication endpoints (brute force / credential stuffing) and on
manual checks (prevents using the monitor to flood a third-party host).
If Redis is unreachable the limiter fails open and logs a warning: rate
limiting is a protection layer, not a reason to take the API down.
"""

import logging
import threading
import time
from typing import Protocol

import redis

from app.core.config import get_settings

logger = logging.getLogger("pulsemonitor.ratelimit")
WINDOW_SECONDS = 60


class RateLimiter(Protocol):
    def hit(self, key: str, limit: int) -> bool:
        """Register one hit; return False when the limit for the current window is exceeded."""
        ...


class RedisRateLimiter:
    def __init__(self, client: redis.Redis) -> None:
        self.client = client

    def hit(self, key: str, limit: int) -> bool:
        window = int(time.time() // WINDOW_SECONDS)
        redis_key = f"pulse:rl:{key}:{window}"
        try:
            pipe = self.client.pipeline()
            pipe.incr(redis_key)
            pipe.expire(redis_key, WINDOW_SECONDS + 5)
            count, _ = pipe.execute()
        except redis.RedisError:
            logger.warning("Rate limiter unavailable, allowing request", exc_info=True)
            return True
        return int(count) <= limit


class InMemoryRateLimiter:
    """Process-local limiter used in tests and when no Redis is configured."""

    def __init__(self) -> None:
        self._hits: dict[str, int] = {}
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int) -> bool:
        window = int(time.time() // WINDOW_SECONDS)
        with self._lock:
            bucket = f"{key}:{window}"
            self._hits[bucket] = self._hits.get(bucket, 0) + 1
            return self._hits[bucket] <= limit

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


_limiter: RateLimiter | None = None


def get_rate_limiter() -> RateLimiter:
    global _limiter
    if _limiter is None:
        settings = get_settings()
        if settings.environment == "test":
            _limiter = InMemoryRateLimiter()
        else:
            _limiter = RedisRateLimiter(redis.Redis.from_url(settings.redis_url))
    return _limiter
