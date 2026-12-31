"""Regression for a pre-existing integer location_id on PostgreSQL."""
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import ProgrammingError

from app import create_app, db, locations
from app.backup import build_full_backup
from app.catalog import Article
from app.database import get_engine, transaction
from app.restore_postgres import restore_postgres

pytestmark = pytest.mark.postgres_only


def legacy_shelves(*, marked=False):
    create_app()
    db.upsert_article(Article("TEST18", "Termometro"))
    for number, path in enumerate(("Sala / 03", "sala/03", "", "Sala / 04"), 1):
        row = db.create_article_batch("TEST18", number, batch_code=f"LOT{number}")
        db.execute("UPDATE article_batches SET location=:path WHERE id=:id",
                   {"path": path, "id": row["id"]})
    with transaction() as conn:
        conn.exec_driver_sql("ALTER TABLE article_batches ALTER COLUMN location_id DROP DEFAULT")
        conn.exec_driver_sql("""ALTER TABLE article_batches ALTER COLUMN location_id
                                TYPE INTEGER USING NULLIF(location_id,'')::integer""")
        conn.exec_driver_sql("""UPDATE article_batches SET location_id =
            CASE WHEN batch_code='LOT3' THEN 91 WHEN batch_code='LOT4' THEN NULL ELSE 47 END""")
        if not marked:
            conn.exec_driver_sql("DELETE FROM app_schema_migrations WHERE version='0.1.5-001'")


def keys():
    return db.fetchall("""SELECT batch_code,quantity,location,legacy_location_id,location_id
                          FROM article_batches ORDER BY batch_code""")


def test_numeric_shelf_boot_twice_and_restore(new_schema, monkeypatch):
    legacy_shelves()

    def start(_):
        return create_app().test_client().get("/ready").status_code

    # Both workers must serialize schema changes, including migration markers.
    with ThreadPoolExecutor(max_workers=2) as workers:
        assert list(workers.map(start, range(2))) == [200, 200]
    a, b, unknown, c = before = keys()
    assert [r["legacy_location_id"] for r in before] == [47, 47, 91, None]
    assert [r["quantity"] for r in before] == [1, 2, 3, 4]
    assert a["location_id"] == b["location_id"] and len(a["location_id"]) == 32
    assert a["location"] == b["location"] == "Sala / 03"
    assert c["location_id"] != a["location_id"] and locations.get(c["location_id"])["name"] == "04"
    assert unknown["location_id"] == unknown["location"] == ""
    assert db.get_article("TEST18")["quantity"] == 10
    assert sorted(row["units"] for row in locations.listing()) == [3, 4]
    assert {m["version"] for m in db.list_migrations()} >= {"0.1.5-001", "0.1.8-001"}
    indexes = inspect(get_engine()).get_indexes("article_batches")
    assert any(i["column_names"] == ["location_id"] for i in indexes)
    assert start(0) == 200 and keys() == before
    with build_full_backup() as archive:
        monkeypatch.setenv("SO_DATABASE_URL", new_schema())
        restore_postgres(archive)
        assert start(0) == 200 and keys() == before
    updated = db.create_article_batch("TEST18", 1, location_id=a["location_id"])
    assert updated["legacy_location_id"] is None
    assert db.get_article("TEST18")["quantity"] == 11


def test_recorded_migration_and_numeric_foreign_key():
    legacy_shelves(marked=True)
    with transaction() as conn:
        conn.exec_driver_sql("CREATE TABLE old_shelves (id INTEGER PRIMARY KEY)")
        conn.exec_driver_sql("INSERT INTO old_shelves VALUES (47),(91)")
        conn.exec_driver_sql("UPDATE article_batches SET location_id=47 WHERE location_id IS NULL")
        conn.exec_driver_sql("""ALTER TABLE article_batches ALTER COLUMN location_id SET DEFAULT 47,
            ALTER COLUMN location_id SET NOT NULL, ADD FOREIGN KEY (location_id) REFERENCES old_shelves(id)""")
    db.init_db()
    assert len(keys()[0]["location_id"]) == 32
    assert inspect(get_engine()).get_foreign_keys("article_batches")[0]["constrained_columns"] == ["legacy_location_id"]
    assert db.create_article_batch("TEST18", 2)["legacy_location_id"] is None


def test_failed_upgrade_is_atomic():
    legacy_shelves()
    db.execute("ALTER TABLE article_batches ADD COLUMN legacy_location_id BIGINT DEFAULT 999")
    with pytest.raises(ProgrammingError) as failure:
        db.init_db()
    assert failure.value.orig.sqlstate == "42701"
    assert keys()[0]["legacy_location_id"] == 999
    assert keys()[0]["location_id"] == 47
    assert not db._migration_applied("0.1.5-001")
    assert not db._migration_applied("0.1.8-001")


def test_existing_text_directory_is_unchanged(app):
    db.upsert_article(Article("T018", "Sensore"))
    batch = db.create_article_batch("T018", 2, location="Sala / 01")
    db.init_db()
    assert "legacy_location_id" not in db.get_article_batch(batch["id"])
    assert db.get_article_batch(batch["id"])["location_id"] == batch["location_id"]
    assert not db._migration_applied("0.1.8-001")
