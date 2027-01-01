from __future__ import annotations

import os
from contextlib import contextmanager
from contextvars import ContextVar
from threading import Lock

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine, URL, make_url

from .paths import project_path


def database_backend() -> str:
    explicit = os.getenv("SO_DATABASE_URL", "").strip()
    backend = explicit.split(":", 1)[0].split("+", 1)[0] if explicit else os.getenv("SO_DATABASE_BACKEND", "sqlite")
    backend = backend.lower().strip()
    if backend == "postgres":
        return "postgresql"
    if backend not in ("sqlite", "postgresql"):
        raise ValueError("SO_DATABASE_BACKEND deve essere sqlite o postgresql.")
    return backend


def _prepare_sqlite_path():
    path = project_path(os.getenv("SO_DB_PATH", "data/store_organizer.sqlite3"))
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise RuntimeError(f"Cannot create SQLite database directory '{path.parent}': {exc}") from exc
    if not os.access(path.parent, os.W_OK):
        raise RuntimeError(f"SQLite database directory is not writable: {path.parent}")
    return path


def database_url() -> URL:
    url = os.getenv("SO_DATABASE_URL", "").strip()
    if database_backend() == "postgresql":
        url = url or os.getenv("SO_POSTGRES_URL", "").strip()
        if not url:
            return URL.create(
                "postgresql+psycopg", username=os.getenv("POSTGRES_USER", "store_organizer"),
                password=os.getenv("POSTGRES_PASSWORD", "store_organizer"),
                host=os.getenv("POSTGRES_HOST", "postgres"), port=int(os.getenv("POSTGRES_PORT", "5432")),
                database=os.getenv("POSTGRES_DB", "store_organizer"),
            )
        parsed = make_url(url)
        if parsed.get_backend_name() not in ("postgres", "postgresql"):
            raise ValueError("SO_POSTGRES_URL deve indicare un database PostgreSQL.")
        return parsed.set(drivername="postgresql+psycopg")
    return make_url(url) if url else URL.create("sqlite", database=str(_prepare_sqlite_path()))


_engine: Engine | None = None
_engine_lock = Lock()
_current: ContextVar[Connection | None] = ContextVar("store_db_connection", default=None)


def get_engine() -> Engine:
    global _engine
    url = database_url()
    with _engine_lock:
        if _engine is None or _engine.url != url:
            if _engine is not None:
                _engine.dispose()
            args = {"check_same_thread": False, "timeout": 30} if url.get_backend_name() == "sqlite" else {}
            _engine = create_engine(url, pool_pre_ping=True, connect_args=args)
        return _engine


@contextmanager
def transaction(*, snapshot=False):
    """Reuse a single connection for nested operations, scoped to this request."""
    existing = _current.get()
    if existing is not None:
        yield existing
        return
    with get_engine().begin() as conn:
        if conn.dialect.name == "sqlite":
            conn.exec_driver_sql("BEGIN" if snapshot else "BEGIN IMMEDIATE")
        elif snapshot:
            conn.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        token = _current.set(conn)
        try:
            yield conn
        finally:
            _current.reset(token)


_maintenance = ContextVar("maintenance_warehouse", default=None)


@contextmanager
def maintenance_scope(wid):
    """Trusted initialization, retention and full backup jobs only."""
    token = _maintenance.set(wid)
    try:
        yield
    finally:
        _maintenance.reset(token)


def warehouse_id():
    if _maintenance.get() is not None:
        return _maintenance.get()
    from flask import g, has_request_context
    if has_request_context():
        return getattr(g, "warehouse_id", 0)
    return 1


def _bindings(sql, params):
    # The caller cannot select a warehouse through submitted form/JSON data.
    if ":active_wh" in sql:
        return {**(params or {}), "active_wh": warehouse_id()}
    return params or {}


def execute(sql: str, params: dict | None = None):
    with transaction() as conn:
        return conn.execute(text(sql), _bindings(sql, params))


@contextmanager
def _reader():
    current = _current.get()
    if current is not None:
        yield current
    else:
        with get_engine().connect() as conn:
            yield conn


def fetchone(sql: str, params: dict | None = None) -> dict | None:
    with _reader() as conn:
        row = conn.execute(text(sql), _bindings(sql, params)).mappings().first()
        return dict(row) if row else None


def fetchall(sql: str, params: dict | None = None) -> list[dict]:
    with _reader() as conn:
        return [dict(row) for row in conn.execute(text(sql), _bindings(sql, params)).mappings().all()]
