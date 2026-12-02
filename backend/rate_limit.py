"""Rate limiting and daily quota enforcement (Redis-backed with in-memory fallback)."""

from __future__ import annotations

import logging
import threading
import time
from collections import defaultdict, deque
from typing import Optional

from fastapi import HTTPException, status

from config import get_settings

logger = logging.getLogger("apexgrid.ratelimit")


class RateLimiter:
    """Thread-safe sliding-window rate limiter with optional Redis backend."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._redis = None
        self._redis_checked = False

    def _get_redis(self):
        if self._redis_checked:
            return self._redis
        self._redis_checked = True
        settings = get_settings()
        if not settings.redis_url:
            return None
        try:
            import redis

            client = redis.Redis.from_url(settings.redis_url, decode_responses=True, socket_timeout=1.5)
            client.ping()
            self._redis = client
        except Exception as exc:
            logger.warning("Redis unavailable for rate limiter (%s); using in-memory", exc)
            self._redis = None
        return self._redis

    def check(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        """Returns (allowed, retry_after_seconds)."""
        r = self._get_redis()
        if r is not None:
            try:
                redis_key = f"apexgrid:rl:{key}"
                pipe = r.pipeline()
                pipe.incr(redis_key)
                pipe.ttl(redis_key)
                count, ttl = pipe.execute()
                if ttl == -1:
                    r.expire(redis_key, window_seconds)
                    ttl = window_seconds
                if count > limit:
                    return False, max(1, int(ttl))
                return True, 0
            except Exception:
                pass

        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._buckets[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= limit:
                retry_after = max(1, int(q[0] + window_seconds - now) + 1)
                return False, retry_after
            q.append(now)
            return True, 0

    def enforce(self, key: str, limit: int, window_seconds: int, detail: str) -> None:
        allowed, retry_after = self.check(key, limit, window_seconds)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=detail,
                headers={"Retry-After": str(retry_after)},
            )

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


rate_limiter = RateLimiter()


def enforce_ai_quotas(user_id: Optional[int], client_ip: str) -> None:
    settings = get_settings()
    rate_limiter.enforce(
        key=f"ai:ip:{client_ip}:min",
        limit=settings.ai_ip_rate_limit_per_min,
        window_seconds=60,
        detail="Too many AI requests from this IP address. Please wait a minute.",
    )
    if user_id is not None:
        rate_limiter.enforce(
            key=f"ai:user:{user_id}:min",
            limit=settings.ai_user_rate_limit_per_min,
            window_seconds=60,
            detail="AI per-minute rate limit exceeded. Please wait briefly.",
        )
        rate_limiter.enforce(
            key=f"ai:user:{user_id}:day",
            limit=settings.ai_user_daily_quota,
            window_seconds=86400,
            detail="Daily AI request quota reached. Try again tomorrow.",
        )
