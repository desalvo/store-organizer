import io
import json
import sqlite3
import zipfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest
from sqlalchemy import inspect

from app import create_app
from app import db
from app.backup import TABLES, build_full_backup
from app.catalog import Article
from app.database import database_url, get_engine, transaction
from app.restore_postgres import restore_postgres


def populate():
    db.upsert_article(Article("0012", "Caffè, prova", description="Prima\nSeconda"), quantity=3)
    db.upsert_brand("ABC", website_url="https://example.invalid")
    batch = db.create_article_batch("0012", 7, "2026-12-29", "X1\nX2", batch_code="A4", purchase_unit_price="4.25", location="Sala / A4")
    db.add_batch_document(batch["id"], "doc.pdf", "test.pdf", "application/pdf", 4)
    db.add_audit_log("admin", "test")
    db.set_config("test.backup", "ripristino")
    return batch["id"]


def test_bootstrap_idempotent(app):
    populate()
    before = db.list_migrations()
    create_app()
    assert before == db.list_migrations()
    assert db.get_article("0012")["quantity"] == 10
    assert len(db.list_users()) == 1


def test_rollback_of_nested_changes(app):
    with pytest.raises(RuntimeError):
        with transaction():
            populate()
            raise RuntimeError("cancel")
    assert db.get_article("0012") is None
    assert db.list_categories()[0]["article_count"] == 0
    assert not db.get_config("test.backup")


def test_concurrent_batches_are_atomic(app):
    db.upsert_article(Article("001", "Primo"))
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda i: db.create_article_batch("001", i, batch_code=str(i)), range(1, 9)))
    assert len({b["id"] for b in results}) == 8
    assert [b["batch_code"] for b in results] == list(map(str, range(1, 9)))
    assert db.get_article("001")["batch_total"] == 36
    assert db.list_articles(min_quantity=35)[0]["quantity"] == 36
    assert not db.list_articles(min_quantity=36)


def test_stock_and_attachment_survive_reimport(app):
    batch_id = populate()
    db.import_articles([Article("0012", "Nuovo nome")], "CSV")
    item = db.get_article("0012")
    assert item["quantity_date"] == "2026-12-29"
    assert item["quantity"] == 10
    assert db.get_article_batch(batch_id)["documents"][0]["stored_filename"] == "test.pdf"


def test_multibatch_requires_identifying_the_batch(login):
    client, headers = login()
    batch_id = populate()
    response = client.post("/api/articles/0012/quantity", headers=headers, json={"quantity": 6})
    assert response.status_code == 409
    assert db.get_article("0012")["quantity"] == 10
    response = client.post(f"/api/batches/{batch_id}", headers=headers, json={"quantity": 6})
    assert response.json["article"]["quantity"] == 9
    assert response.json["batch"]["purchase_unit_price"] == "4.25"
    assert client.post("/api/articles/999/quantity", headers=headers, json={"quantity": 1}).status_code == 404


def test_bad_quantity_cannot_delete_stock(login):
    client, headers = login()
    batch_id = populate()
    db.set_config("articles.delete_zero_quantity_batches", "1")
    for value in (-1, 2.5, None, "NaN", 2**31, True, ""):
        resp = client.post(f"/api/batches/{batch_id}", headers=headers, json={"quantity": value})
        assert resp.status_code == 400
        assert db.get_article_batch(batch_id)["quantity"] == 7


def test_backup_files_and_qr(login, tmp_path):
    client, _ = login()
    batch_id = populate()
    upload = tmp_path / "uploads" / "batches" / str(batch_id)
    upload.mkdir(parents=True)
    (upload / "test.pdf").write_bytes(b"test")
    data = tmp_path / "data"
    data.mkdir()
    (data / "articles.json").write_text("[]")
    (data / "old.sqlite3").write_bytes(b"old")
    (data / "link").symlink_to(tmp_path / "store.sqlite3")
    qr = client.get(f"/batches/{batch_id}/qr.svg")
    assert qr.mimetype == "image/svg+xml" and b"<svg" in qr.data
    response = client.get("/admin/backup")
    assert response.status_code == 200 and response.cache_control.no_store
    with zipfile.ZipFile(io.BytesIO(response.data)) as zf:
        assert zf.testzip() is None
        assert zf.read(f"uploads/batches/{batch_id}/test.pdf") == b"test"
        assert zf.read("data/articles.json") == b"[]"
        assert "data/link" not in zf.namelist() and "data/old.sqlite3" not in zf.namelist()
        assert json.loads(zf.read("exports/articles.json"))[0]["quantity"] == 10


@pytest.mark.sqlite_only
def test_sqlite_wal_snapshot_restores_active_url(tmp_path, monkeypatch):
    active = tmp_path / "active.sqlite3"
    monkeypatch.setenv("SO_DATABASE_URL", "sqlite:///" + str(active))
    create_app()
    with closing(sqlite3.connect(active)) as live:
        assert live.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
        populate()
        with build_full_backup() as backup, zipfile.ZipFile(backup) as zf:
            snapshot = tmp_path / "copy.sqlite3"
            snapshot.write_bytes(zf.read("database/store_organizer.sqlite3"))
        with closing(sqlite3.connect(snapshot)) as restored:
            assert restored.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert restored.execute("SELECT SUM(quantity) FROM article_batches").fetchone() == (10,)
            assert restored.execute("SELECT count(*) FROM batch_documents").fetchone() == (1,)


@pytest.mark.postgres_only
def test_postgres_restore_all_tables_and_identity(app, new_schema, monkeypatch):
    batch_id = populate()
    password_hash = db.get_user_by_username("admin")["password_hash"]
    with build_full_backup() as archive:
        with pytest.raises(ValueError, match="già tabelle"):
            restore_postgres(archive)
        monkeypatch.setenv("SO_DATABASE_URL", new_schema())
        counts = restore_postgres(archive)
        assert set(counts) == set(TABLES) and counts["catalog_cards"] == 0
        assert min(count for name,count in counts.items() if name != "catalog_cards") > 0
        assert db.get_user_by_username("admin")["password_hash"] == password_hash
        assert db.get_config("test.backup") == "ripristino"
        assert db.get_article("0012")["description"] == "Prima\nSeconda"
        assert db.get_article_batch(batch_id)["documents"][0]["stored_filename"] == "test.pdf"
        assert db.locations.get(db.get_article_batch(batch_id)["location_id"])["name"] == "A4"
        assert db.create_article_batch("0012", 1)["id"] > batch_id
        assert db.get_article("0012")["quantity"] == 11


@pytest.mark.postgres_only
def test_incomplete_restore_rolls_back(app, new_schema, monkeypatch):
    populate()
    damaged = io.BytesIO()
    with build_full_backup() as archive, zipfile.ZipFile(archive) as src, zipfile.ZipFile(damaged, "w") as out:
        for name in src.namelist():
            if not name.endswith("/audit_log.csv"):
                out.writestr(name, src.read(name))
    monkeypatch.setenv("SO_DATABASE_URL", new_schema())
    with pytest.raises(KeyError):
        restore_postgres(damaged)
    assert inspect(get_engine()).get_table_names() == []


def test_database_credentials_are_not_url_fragments(monkeypatch):
    monkeypatch.delenv("SO_DATABASE_URL", raising=False)
    monkeypatch.setenv("SO_DATABASE_BACKEND", "postgresql")
    monkeypatch.setenv("POSTGRES_PASSWORD", "test@host:100%/x#?")
    monkeypatch.setenv("POSTGRES_HOST", "database")
    url = database_url()
    assert url.host == "database" and url.password == "test@host:100%/x#?"
    assert url.password not in str(url)
