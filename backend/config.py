"""Application configuration and environment validation for ApexGrid."""

from __future__ import annotations

import os
import secrets
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

_DEV_FALLBACK_SECRET = secrets.token_urlsafe(32)


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int, *, minimum: int | None = None) -> int:
    raw = os.environ.get(name)
    try:
        val = int(raw) if raw is not None else default
    except ValueError:
        val = default
    if minimum is not None and val < minimum:
        return minimum
    return val


def _env_float(name: str, default: float, *, minimum: float | None = None) -> float:
    raw = os.environ.get(name)
    try:
        val = float(raw) if raw is not None else default
    except ValueError:
        val = default
    if minimum is not None and val < minimum:
        return minimum
    return val


@dataclass(frozen=True)
class Settings:
    app_env: str
    is_production: bool
    enable_docs: bool
    secret_key: str
    jwt_algorithm: str
    access_token_exp_minutes: int
    database_url: str
    redis_url: str | None
    cache_dir: str
    cors_origins: tuple[str, ...]
    jolpica_base: str
    ergast_fallback_base: str | None
    openf1_base: str
    ergast_cache_ttl_hours: int
    enable_fastf1: bool
    enable_snapshot_fallback: bool
    gemini_api_key: str | None
    gemini_model: str
    gemini_fallback_model: str
    gemini_temperature: float
    gemini_max_output_tokens: int
    gemini_timeout_seconds: float
    ai_user_rate_limit_per_min: int
    ai_user_daily_quota: int
    ai_ip_rate_limit_per_min: int
    ws_max_connections_per_room: int
    ws_max_connections_per_user: int
    ws_msg_rate_limit_per_10s: int
    log_level: str


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    app_env = os.environ.get("APP_ENV", "development").strip().lower()
    if app_env not in {"development", "test", "production"}:
        app_env = "development"
    is_production = app_env == "production"

    secret_key = (os.environ.get("JWT_SECRET_KEY") or os.environ.get("SECRET_KEY") or "").strip()
    if not secret_key:
        if is_production:
            raise RuntimeError("JWT_SECRET_KEY must be set in production")
        secret_key = _DEV_FALLBACK_SECRET

    default_db_path = Path(tempfile.gettempdir()) / "apexgrid" / "apexgrid.db"
    default_db_path.parent.mkdir(parents=True, exist_ok=True)
    database_url = (os.environ.get("DATABASE_URL") or "").strip()
    if not database_url:
        if is_production:
            raise RuntimeError("DATABASE_URL must be set in production")
        database_url = f"sqlite:///{default_db_path.as_posix()}"

    raw_cors = os.environ.get("CORS_ORIGINS", "")
    if raw_cors.strip():
        cors_origins = tuple(o.strip().rstrip("/") for o in raw_cors.split(",") if o.strip())
        if not is_production:
            for dev_origin in ("http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:3010", "http://127.0.0.1:3010"):
                if dev_origin not in cors_origins:
                    cors_origins = (*cors_origins, dev_origin)
    elif is_production:
        raise RuntimeError("CORS_ORIGINS must be explicitly configured in production")
    else:
        cors_origins = ("http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:3010", "http://127.0.0.1:3010")

    if is_production and "*" in cors_origins:
        raise RuntimeError("Wildcard CORS origin '*' is not permitted in production")

    default_cache_dir = Path(tempfile.gettempdir()) / "apexgrid" / "cache"
    cache_dir = (os.environ.get("CACHE_DIR") or str(default_cache_dir)).strip()
    Path(cache_dir).mkdir(parents=True, exist_ok=True)

    enable_docs = _env_bool("ENABLE_DOCS", not is_production)
    redis_url = (os.environ.get("REDIS_URL") or "").strip() or None
    gemini_api_key = (os.environ.get("GEMINI_API_KEY") or "").strip() or None
    if gemini_api_key and gemini_api_key.startswith("your-"):
        gemini_api_key = None

    return Settings(
        app_env=app_env,
        is_production=is_production,
        enable_docs=enable_docs,
        secret_key=secret_key,
        jwt_algorithm="HS256",
        access_token_exp_minutes=_env_int("JWT_EXPIRE_MINUTES", 60 * 24, minimum=5),
        database_url=database_url,
        redis_url=redis_url,
        cache_dir=cache_dir,
        cors_origins=cors_origins,
        jolpica_base=(
            os.environ.get("JOLPICA_BASE")
            or os.environ.get("ERGAST_BASE")
            or "https://api.jolpi.ca/ergast/f1"
        ).rstrip("/"),
        ergast_fallback_base=(os.environ.get("ERGAST_FALLBACK_BASE") or "").strip().rstrip("/") or None,
        openf1_base=(os.environ.get("OPENF1_BASE") or "https://api.openf1.org/v1").rstrip("/"),
        ergast_cache_ttl_hours=_env_int("ERGAST_CACHE_TTL_HOURS", 1, minimum=1),
        enable_fastf1=_env_bool("ENABLE_FASTF1", True),
        enable_snapshot_fallback=_env_bool("ENABLE_SNAPSHOT_FALLBACK", True),
        gemini_api_key=gemini_api_key,
        gemini_model=(os.environ.get("GEMINI_MODEL") or "gemini-3.8-flash").strip(),
        gemini_fallback_model=(os.environ.get("GEMINI_FALLBACK_MODEL") or "gemini-3.5-flash-lite").strip(),
        gemini_temperature=min(2.0, _env_float("GEMINI_TEMPERATURE", 0.4, minimum=0.0)),
        gemini_max_output_tokens=_env_int("GEMINI_MAX_OUTPUT_TOKENS", 512, minimum=64),
        gemini_timeout_seconds=_env_float("GEMINI_TIMEOUT_SECONDS", 15.0, minimum=2.0),
        ai_user_rate_limit_per_min=_env_int("AI_USER_RATE_LIMIT_PER_MIN", 10, minimum=1),
        ai_user_daily_quota=_env_int("AI_USER_DAILY_QUOTA", 100, minimum=1),
        ai_ip_rate_limit_per_min=_env_int("AI_IP_RATE_LIMIT_PER_MIN", 20, minimum=1),
        ws_max_connections_per_room=_env_int("WS_MAX_CONNECTIONS_PER_ROOM", 200, minimum=2),
        ws_max_connections_per_user=_env_int("WS_MAX_CONNECTIONS_PER_USER", 4, minimum=1),
        ws_msg_rate_limit_per_10s=_env_int("WS_MSG_RATE_LIMIT_PER_10S", 8, minimum=1),
        log_level=(os.environ.get("LOG_LEVEL") or "INFO").strip().upper(),
    )
