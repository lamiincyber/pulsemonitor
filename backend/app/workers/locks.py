import contextlib
import logging
from collections.abc import Iterator

import redis

from app.core.config import get_settings

logger = logging.getLogger("pulsemonitor.locks")
_client: redis.Redis | None = None


def _redis() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis.from_url(get_settings().redis_url)
    return _client


@contextlib.contextmanager
def single_flight(key: str, ttl_seconds: int) -> Iterator[bool]:
    """Best-effort distributed lock. Yields False if someone else holds ``key``.

    The TTL guarantees the lock disappears even if the holder crashes.
    """
    lock = _redis().lock(f"pulse:lock:{key}", timeout=ttl_seconds, blocking=False)
    acquired = lock.acquire(blocking=False)
    try:
        yield acquired
    finally:
        if acquired:
            with contextlib.suppress(redis.exceptions.LockError):
                lock.release()
