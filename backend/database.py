"""SQLAlchemy database engine, session management, and schema initialization."""

from __future__ import annotations

import logging
import tempfile
from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from config import get_settings

logger = logging.getLogger("apexgrid.database")


class Base(DeclarativeBase):
    pass


def _make_engine(database_url: str):
    if database_url.startswith("sqlite"):
        kwargs: dict = {
            "connect_args": {"check_same_thread": False},
            "future": True,
        }
        if database_url in {"sqlite://", "sqlite:///:memory:"}:
            kwargs["poolclass"] = StaticPool
        eng = create_engine(database_url, **kwargs)

        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return eng

    return create_engine(
        database_url,
        connect_args={"connect_timeout": 3},
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
        future=True,
    )


def _init_engine_with_dev_fallback():
    settings = get_settings()
    primary = _make_engine(settings.database_url)
    if settings.is_production or settings.database_url.startswith("sqlite"):
        return primary
    try:
        with primary.connect() as conn:
            conn.execute(text("SELECT 1"))
        return primary
    except Exception as exc:
        fallback_path = Path(tempfile.gettempdir()) / "apexgrid" / "apexgrid.db"
        fallback_path.parent.mkdir(parents=True, exist_ok=True)
        fallback_url = f"sqlite:///{fallback_path.as_posix()}"
        logger.warning(
            "Configured DATABASE_URL is unreachable in %s (%s); falling back to local SQLite at %s",
            settings.app_env,
            exc,
            fallback_path,
        )
        return _make_engine(fallback_url)


engine = _init_engine_with_dev_fallback()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_db_health() -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def ensure_schema_columns() -> None:
    """Safely add missing columns when upgrading an existing users/posts database."""
    from sqlalchemy import inspect

    try:
        insp = inspect(engine)
        if "users" in insp.get_table_names():
            existing = {c["name"] for c in insp.get_columns("users")}
            alters: list[str] = []
            if "password_hash" not in existing:
                alters.append("ALTER TABLE users ADD COLUMN password_hash VARCHAR(255) NOT NULL DEFAULT ''")
            if "role" not in existing:
                alters.append("ALTER TABLE users ADD COLUMN role VARCHAR(20) NOT NULL DEFAULT 'user'")
            if "is_banned" not in existing:
                alters.append("ALTER TABLE users ADD COLUMN is_banned BOOLEAN NOT NULL DEFAULT FALSE")
            if "avatar_url" not in existing:
                alters.append("ALTER TABLE users ADD COLUMN avatar_url TEXT")
            if alters:
                with engine.begin() as conn:
                    for stmt in alters:
                        conn.execute(text(stmt))
    except Exception:
        pass
