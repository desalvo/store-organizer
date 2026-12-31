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


def old_directory():
    with transaction() as conn:
        conn.exec_driver_sql("DROP TABLE locations")
        conn.exec_driver_sql("""CREATE TABLE locations (
            id INTEGER PRIMARY KEY, parent_id INTEGER REFERENCES locations(id),
            name TEXT NOT NULL, description TEXT, code TEXT NOT NULL UNIQUE)""")
        conn.exec_driver_sql("""INSERT INTO locations VALUES
            (1, NULL, 'Sala', NULL, 'S'),
            (47, 1, '03', 'Cassetto', 'S3'),
            (91, 1, '05', NULL, 'S5'),
            (98, 1, '06', 'Libero', 'S6')""")
        conn.exec_driver_sql("""ALTER TABLE article_batches ADD FOREIGN KEY (location_id)
                                REFERENCES locations(id)""")


@pytest.mark.parametrize("marked", [False, True])
def test_legacy_directory_boot_and_restore(marked, new_schema, monkeypatch, login):
    legacy_shelves(marked=marked)
    old_directory()

    def start(_):
        return create_app().test_client().get("/ready").status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert list(workers.map(start, range(2))) == [200, 200]
    a, b, by_id, by_path = before = keys()
    assert a["location_id"] == b["location_id"] and len(a["location_id"]) == 32
    assert a["location"] == b["location"] == "Sala / 03"
    assert locations.get(a["location_id"])["notes"] == "Cassetto"
    assert by_id["location"] == "Sala / 05" and by_id["legacy_location_id"] == 91
    assert by_path["location"] == "Sala / 04" and by_path["legacy_location_id"] is None
    assert [r["quantity"] for r in before] == [1, 2, 3, 4]
    directory = locations.listing()
    assert {r["label"]: r["units"] for r in directory} == {
        "Sala": 0, "Sala / 03": 3, "Sala / 04": 4, "Sala / 05": 3, "Sala / 06": 0}
    assert db.fetchone("SELECT code FROM legacy_locations WHERE id=98")["code"] == "S6"
    assert db._migration_applied("0.1.9-001")
    fk, = inspect(get_engine()).get_foreign_keys("article_batches")
    assert (fk["constrained_columns"], fk["referred_table"]) == (["legacy_location_id"], "legacy_locations")
    assert start(0) == 200 and keys() == before
    client, headers = login()
    assert client.get("/locations/" + a["location_id"]).status_code == 200
    assert client.post("/api/locations", headers=headers, data={"name":"03", "position":"sala"}).status_code == 409
    temp = locations.save(locations.fields("Nuova"))
    locations.remove(temp["uid"])
    with build_full_backup() as archive:
        monkeypatch.setenv("SO_DATABASE_URL", new_schema())
        restore_postgres(archive)
        assert start(0) == 200 and keys() == before
        assert locations.listing() == directory
    locations.save(locations.fields("C", "Area"), a["location_id"])
    assert [r["location"] for r in keys()] == ["Area / C", "Area / C", "Sala / 05", "Sala / 04"]
    assert db.create_article_batch("TEST18", 2, location_id=a["location_id"])["legacy_location_id"] is None


def test_partial_directory_preserves_links_without_norm():
    create_app()
    db.upsert_article(Article("TEST19", "Sonda"))
    place = locations.ensure(locations.fields("A", "Laboratorio", "Utensili"), "ext-1")
    batch = db.create_article_batch("TEST19", 1, location_id=place["uid"])
    db.execute("ALTER TABLE locations DROP COLUMN norm")
    db.init_db()
    assert db.get_article_batch(batch["id"])["location_id"] == place["uid"]
    assert locations.get(place["uid"]) == {**place, "external_id":"ext-1"}
    assert locations.ensure(locations.fields("a", "laboratorio"))["uid"] == place["uid"]
    assert db._migration_applied("0.1.9-001")


def test_directory_name_collision_rolls_back():
    legacy_shelves()
    old_directory()
    db.execute("CREATE TABLE legacy_locations (sentinel integer)")
    with pytest.raises(ProgrammingError) as failure:
        db.init_db()
    assert failure.value.orig.sqlstate == "42P07"
    assert db.fetchone("SELECT code FROM locations WHERE id=47")["code"] == "S3"
    assert db.fetchone("SELECT location_id FROM article_batches WHERE batch_code='LOT1'")["location_id"] == 47
    assert not db._migration_applied("0.1.9-001")
    assert not db._migration_applied("0.1.8-001")


def test_duplicate_names_keep_independent_stock():
    legacy_shelves()
    old_directory()
    db.execute("UPDATE locations SET name='03' WHERE id=91")
    db.init_db()
    a, b, other, _ = keys()
    assert a["location_id"] == b["location_id"] != other["location_id"]
    assert other["location"] == "Sala / 03 [91]"
    assert sum(r["units"] for r in locations.listing()) == 10


def test_flat_directory_and_conflicting_paths_preserve_recorded_stock():
    legacy_shelves()
    with transaction() as conn:
        conn.exec_driver_sql("DROP TABLE locations")
        conn.exec_driver_sql("CREATE TABLE locations (id INTEGER PRIMARY KEY, name TEXT NOT NULL)")
        conn.exec_driver_sql("INSERT INTO locations VALUES (47,'03'), (91,'Retro'), (101,'Vuoto')")
        conn.exec_driver_sql("UPDATE article_batches SET location_id=91 WHERE batch_code='LOT4'")
    db.init_db()
    a, b, by_id, different = keys()
    assert a["location_id"] == b["location_id"]
    assert a["location"] == b["location"] == "Sala / 03"
    assert by_id["legacy_location_id"] == different["legacy_location_id"] == 91
    assert by_id["location"] == "Retro"
    assert different["location"] == "Sala / 04"
    assert {r["label"]: r["units"] for r in locations.listing()} == {
        "Sala / 03": 3, "Retro": 3, "Sala / 04": 4, "Vuoto": 0}


def test_missing_unique_index_and_recovery_with_existing_uids():
    create_app()
    place = locations.save(locations.fields("Sud"))
    db.execute("ALTER TABLE locations DROP CONSTRAINT locations_norm_key")
    db.init_db()
    assert locations.get(place["uid"]) == place
    assert locations.ensure(locations.fields("Nord"))["uid"] != place["uid"]
    with pytest.raises(ValueError):
        locations.save(locations.fields("nord"))
    db.init_db()
    assert len(locations.listing()) == 2


def test_place_schema_ids_paths_codes_and_restore(login, new_schema, monkeypatch):
    from pathlib import Path
    db.upsert_article(Article("TEST19", "Sonda"), quantity=28)
    with transaction() as conn:
        conn.exec_driver_sql("DROP TABLE article_batches, locations")
        conn.exec_driver_sql((Path(__file__).parent / "fixtures/legacy_places.sql").read_text())
        conn.exec_driver_sql("""INSERT INTO locations(place,position,qr_code,notes) VALUES
            ('03','Sala','STOCK-A','Cassetto'), ('04','Sala','https://old.invalid/qr/456','Libero'),
            ('05','Sala','STOCK-C',NULL), ('03','Ufficio','STOCK-D','Armadio'),
            ('A/B',NULL,'REPEAT',''), ('06',NULL,'REPEAT',''), ('In uso',NULL,'TEST19','')""")
        conn.exec_driver_sql("""INSERT INTO article_batches
            (article_barcode,batch_code,quantity,location_id,location,serial_numbers,notes,purchase_currency)
            VALUES ('TEST19','A',1,1,'03','001','lotto','EUR'),
                   ('TEST19','B',2,1,'03 / Sala','','',''),
                   ('TEST19','C',3,3,NULL,'','',''),
                   ('TEST19','D',4,4,'Ufficio / 03','','',''),
                   ('TEST19','E',5,90,'Archivio / 01','','',''),
                   ('TEST19','F',6,91,'','','',''),
                   ('TEST19','G',7,NULL,'Sala / 05','','','')""")
        conn.exec_driver_sql("DELETE FROM app_schema_migrations WHERE version='0.1.5-001'")
    assert create_app().test_client().get("/ready").status_code == 200
    before = keys()
    assert [r["location"] for r in before] == [
        "Sala / 03","Sala / 03","Sala / 05","Ufficio / 03","Archivio / 01","","Sala / 05"]
    assert [r["legacy_location_id"] for r in before] == [1,1,3,4,90,91,None]
    assert [r["quantity"] for r in before] == [1,2,3,4,5,6,7]
    assert before[0]["location_id"] == before[1]["location_id"] != before[3]["location_id"]
    assert before[2]["location_id"] == before[6]["location_id"]
    assert before[5]["location_id"] == ""
    assert db.fetchone("SELECT serial_numbers,notes,purchase_currency FROM article_batches WHERE id=1") == {
        "serial_numbers":"001", "notes":"lotto", "purchase_currency":"EUR"}
    assert db.fetchone("SELECT count(*) AS n FROM legacy_locations")["n"] == 7
    shelves = locations.listing()
    assert len(shelves) == 8
    original = {r["legacy_id"]: r for r in shelves}
    assert original["1"]["notes"] == "Cassetto" and original["1"]["units"] == 3
    assert original["2"]["units"] == 0 and original["2"]["notes"] == "Libero"
    assert original["3"]["units"] == 10 and original["5"]["name"] == "A/B"
    assert db.get_article("TEST19")["quantity"] == 28
    assert db._migration_applied("0.1.9-001")
    db.init_db()
    assert keys() == before and locations.listing() == shelves
    with build_full_backup() as archive:
        monkeypatch.setenv("SO_DATABASE_URL", new_schema())
        restore_postgres(archive)
        db.init_db()
    assert keys() == before and locations.listing() == shelves
    uid = original["1"]["uid"]
    locations.save(locations.fields("Nuovo", "Magazzino"), uid)
    client, headers = login()

    def scan(value, mode="local"):
        return client.post("/api/reader", headers=headers, data={"code":value, "mode":mode})

    for code in ("STOCK-A", "https://old.invalid/locations/1", "STORE-ORGANIZER-LOCATION:"+uid):
        assert scan(code).json["target"] == "/locations/" + uid
    assert scan("1", "place").json["target"] == "/locations/" + uid
    assert client.get("/locations/1").location == "/locations/" + uid
    assert scan("https://old.invalid/qr/456").json["target"] == "/locations/" + original["2"]["uid"]
    assert scan("REPEAT").status_code == 409
    assert scan("TEST19").status_code == 409
    assert scan("TEST19", "place").json["target"] == "/locations/" + original["7"]["uid"]
    assert client.get("/print-labels?item=location:"+uid).status_code == 200
    locations.remove(original["2"]["uid"])
    assert "target" not in scan("https://old.invalid/qr/456").json
    assert client.get("/locations/2").status_code == 404
    assert db.create_article_batch("TEST19", 1, location_id=uid)["id"] == 8


def test_restore_pre_alias_directory(app, new_schema, monkeypatch):
    uid = locations.save(locations.fields("Nord"))["uid"]
    db.execute("ALTER TABLE locations DROP COLUMN legacy_id, DROP COLUMN legacy_qr")
    with build_full_backup() as archive:
        monkeypatch.setenv("SO_DATABASE_URL", new_schema())
        restore_postgres(archive)
        db.init_db()
    assert locations.get(uid)["legacy_qr"] == ""
