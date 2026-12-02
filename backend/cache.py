"""Durable cache layer backed by Redis (optional) and SQL database."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import delete

from config import get_settings
from database import SessionLocal
from models import ApiCacheEntry

logger = logging.getLogger("apexgrid.cache")

_redis_client = None
_redis_init_attempted = False


def _get_redis():
    global _redis_client, _redis_init_attempted
    if _redis_init_attempted:
        return _redis_client
    _redis_init_attempted = True
    settings = get_settings()
    if not settings.redis_url:
        return None
    try:
        import redis

        client = redis.Redis.from_url(settings.redis_url, decode_responses=True, socket_timeout=2.0)
        client.ping()
        _redis_client = client
        logger.info("Durable cache using Redis")
    except Exception as exc:
        logger.warning("Redis unavailable for cache (%s); falling back to DB cache", exc)
        _redis_client = None
    return _redis_client


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_cached(key: str) -> Optional[Any]:
    r = _get_redis()
    if r is not None:
        try:
            raw = r.get(f"apexgrid:cache:{key}")
            if raw is not None:
                return json.loads(raw)
        except Exception as exc:
            logger.debug("Redis cache read failed for %s: %s", key, exc)

    now = datetime.now(timezone.utc)
    try:
        with SessionLocal() as db:
            entry = db.get(ApiCacheEntry, key[:255])
            if entry is None:
                return None
            if _as_utc(entry.expires_at) <= now:
                try:
                    db.execute(delete(ApiCacheEntry).where(ApiCacheEntry.cache_key == entry.cache_key))
                    db.commit()
                except Exception:
                    db.rollback()
                return None
            return json.loads(entry.payload_json)
    except Exception as exc:
        logger.debug("DB cache read failed for %s: %s", key, exc)
        return None


def set_cached(key: str, data: Any, ttl_seconds: int) -> None:
    if ttl_seconds <= 0:
        return
    serialized = json.dumps(data, separators=(",", ":"), default=str)

    r = _get_redis()
    if r is not None:
        try:
            r.setex(f"apexgrid:cache:{key}", ttl_seconds, serialized)
        except Exception as exc:
            logger.debug("Redis cache write failed for %s: %s", key, exc)

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=ttl_seconds)
    k = key[:255]
    with SessionLocal() as db:
        try:
            entry = db.get(ApiCacheEntry, k)
            if entry is None:
                entry = ApiCacheEntry(
                    cache_key=k,
                    payload_json=serialized,
                    expires_at=expires_at,
                    updated_at=now,
                )
                db.add(entry)
            else:
                entry.payload_json = serialized
                entry.expires_at = expires_at
                entry.updated_at = now
            db.commit()
        except Exception as exc:
            db.rollback()
            logger.debug("DB cache write failed for %s: %s", key, exc)


def reset_cache_for_tests() -> None:
    with SessionLocal() as db:
        try:
            db.execute(delete(ApiCacheEntry))
            db.commit()
        except Exception:
            db.rollback()
