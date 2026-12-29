import os
import re
import sys
import uuid
from pathlib import Path

import pytest
import requests
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.schema import CreateSchema, DropSchema

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session")
def pg_engine():
    url = os.getenv("SO_TEST_POSTGRES_URL")
    if not url:
        yield None
        return
    engine = create_engine(url)
    assert engine.dialect.name == "postgresql"
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def new_schema(pg_engine):
    schemas = []

    def make_schema():
        schema = "so_test_" + uuid.uuid4().hex
        with pg_engine.begin() as conn:
            conn.execute(CreateSchema(schema))
        schemas.append(schema)
        return make_url(pg_engine.url).update_query_dict(
            {"options": f"-csearch_path={schema}"}
        ).render_as_string(hide_password=False)

    yield make_schema
    for schema in reversed(schemas):
        with pg_engine.begin() as conn:
            conn.execute(DropSchema(schema, cascade=True))


@pytest.fixture(autouse=True)
def isolated(request, tmp_path, monkeypatch, pg_engine, new_schema):
    for key in ("SO_DATABASE_URL", "SO_POSTGRES_URL", "SO_DISABLE_CSRF", "SO_SESSION_COOKIE_SECURE",
                "SO_PRODUCTION", "SO_SEED_SAMPLE_ARTICLES", "ADMIN_USERNAME", "ADMIN_INITIAL_PASSWORD"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("SO_DATABASE_BACKEND", "sqlite")
    monkeypatch.setenv("SO_DB_PATH", str(tmp_path / "store.sqlite3"))
    monkeypatch.setenv("SO_UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("STORE_ORGANIZER_DATA_DIR", str(tmp_path / "data"))
    if pg_engine is not None and not request.node.get_closest_marker("sqlite_only"):
        monkeypatch.setenv("SO_DATABASE_URL", new_schema())

    def offline(*args, **kwargs):
        raise requests.ConnectionError("Offline test environment")

    monkeypatch.setattr(requests.Session, "request", offline)


@pytest.fixture
def app():
    from app import create_app
    application = create_app()
    application.testing = True
    return application


@pytest.fixture
def login(app):
    def sign_in(username="admin", password="admin"):
        client = app.test_client()
        html = client.get("/login").get_data(as_text=True)
        csrf = re.search('name="csrf_token" value="([^"]+)"', html)[1]
        response = client.post("/login", data=dict(username=username, password=password, csrf_token=csrf))
        assert response.status_code == 302
        html = client.get("/").get_data(as_text=True)
        return client, {"X-CSRFToken": re.search('name="csrf-token" content="([^"]+)"', html)[1]}
    return sign_in


def pytest_collection_modifyitems(config, items):
    disabled = "sqlite_only" if os.getenv("SO_TEST_POSTGRES_URL") else "postgres_only"
    selected = [item for item in items if not item.get_closest_marker(disabled)]
    config.hook.pytest_deselected(items=[item for item in items if item.get_closest_marker(disabled)])
    items[:] = selected
