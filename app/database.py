from __future__ import annotations

import os

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from .paths import project_path

SQLITE_PATH = project_path(os.getenv("SDR_DB_PATH", "data/store_organizer.sqlite3"))


def database_backend() -> str:
    explicit_url = os.getenv("SDR_DATABASE_URL", "").strip()
    if explicit_url:
        if explicit_url.startswith("postgres://") or explicit_url.startswith("postgresql"):
            return "postgresql"
        return "sqlite"
    return os.getenv("SDR_DATABASE_BACKEND", "sqlite").lower()


def _prepare_sqlite_path():
    path = project_path(os.getenv("SDR_DB_PATH", str(SQLITE_PATH)))
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise RuntimeError(f"Cannot create SQLite database directory '{path.parent}': {exc}") from exc
    if not path.parent.is_dir():
        raise RuntimeError(f"SQLite database directory does not exist: {path.parent}")
    if not os.access(path.parent, os.W_OK):
        raise RuntimeError(
            f"SQLite database directory is not writable: {path.parent}. "
            "Fix volume ownership/permissions or use PostgreSQL."
        )
    return path


def database_url() -> str:
    explicit = os.getenv("SDR_DATABASE_URL", "").strip()
    if explicit:
        if explicit.startswith("postgres://"):
            explicit = explicit.replace("postgres://", "postgresql+psycopg://", 1)
        elif explicit.startswith("postgresql://"):
            explicit = explicit.replace("postgresql://", "postgresql+psycopg://", 1)
        return explicit
    if database_backend() == "postgresql":
        return os.getenv(
            "SDR_POSTGRES_URL",
            "postgresql+psycopg://store_organizer:store_organizer@postgres:5432/store_organizer",
        )
    return f"sqlite:///{_prepare_sqlite_path()}"


_engine: Engine | None = None
_engine_url: str | None = None


def get_engine() -> Engine:
    global _engine, _engine_url
    current_url = database_url()
    if _engine is None or _engine_url != current_url:
        if _engine is not None:
            _engine.dispose()
        kwargs = {"future": True, "pool_pre_ping": True}
        if database_backend() == "sqlite":
            kwargs["connect_args"] = {"check_same_thread": False}
        _engine = create_engine(current_url, **kwargs)
        _engine_url = current_url
    return _engine


def execute(sql: str, params: dict | None = None):
    with get_engine().begin() as conn:
        return conn.execute(text(sql), params or {})


def fetchone(sql: str, params: dict | None = None) -> dict | None:
    with get_engine().connect() as conn:
        row = conn.execute(text(sql), params or {}).mappings().first()
        return dict(row) if row else None


def fetchall(sql: str, params: dict | None = None) -> list[dict]:
    with get_engine().connect() as conn:
        return [dict(row) for row in conn.execute(text(sql), params or {}).mappings().all()]
