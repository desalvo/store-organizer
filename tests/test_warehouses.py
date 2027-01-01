"""Access, identification, isolation, sharing and recovery on both database engines."""

import io
import json
import re
import zipfile

from app import db, locations
from app.backup import build_full_backup
from app.catalog import Article
from app.database import database_backend, fetchall, fetchone, maintenance_scope
from app.restore_files import stage_backup
from app.restore_postgres import restore_postgres

ADMIN = "/admin/warehouses"
MANUAL = "/api/articles/manual"


def manage(client, headers, action, **data):
    response = client.post(ADMIN, headers=headers, data=dict(action=action, **data))
    assert response.status_code == 302
    assert client.get(ADMIN).status_code == 200


def switch(client, headers, wid):
    assert (
        client.post("/warehouse/select", headers=headers, data=dict(warehouse_id=wid)).status_code == 302
    )
    page = client.get("/").text
    return {"X-CSRFToken": re.search('name="csrf-token" content="([^"]+)"', page)[1]}


def answer(response, headers, *, independent=False):
    assert response.status_code == 409
    data = response.json
    assert len(data["catalog_choice"]) == 1
    proposal = data["catalog_choice"][0]
    assert set(proposal) == {"token", "name", "brand"}
    token = "new" if independent else proposal["token"]
    return {**headers, "X-Catalog-Choices": json.dumps({data["choice_key"]: token})}


def test_default_rename_archive_and_duplicate_paths(login):
    c, h = login()
    assert fetchall("SELECT id,name FROM warehouses") == [dict(id=1, name="Default")]
    manage(c, h, "archive", warehouse_id=1)
    manage(c, h, "rename", warehouse_id=1, name="Deposito")
    db.init_db()
    assert fetchall("SELECT id,name FROM warehouses WHERE archived=0") == [dict(id=1, name="Deposito")]
    manage(c, h, "create", name=" deposito ")
    manage(c, h, "create", name="Laboratorio")
    assert len(fetchall("SELECT id FROM warehouses")) == 2
    path = dict(building="A", floor_name="1", room="Sud", position="III", name="Scaffale")
    first = c.post("/api/locations", headers=h, data=path).json
    assert first["label"] == "A / 1 / Sud / III / Scaffale"
    assert c.post("/api/locations", headers=h, data=path).status_code == 409
    assert c.post("/api/locations", headers=h, data=dict(path, room="Est")).status_code == 201
    old = h
    h = switch(c, h, 2)
    assert c.post("/api/locations", headers=old, data=path).status_code == 400
    assert c.get("/api/articles", headers={"X-Store-Warehouse": "1"}).status_code == 409
    second = c.post("/api/locations", headers=h, data=path).json
    assert first["uid"] != second["uid"]
    assert c.get("/locations/" + first["uid"] + "/qr.svg").status_code == 404
    assert c.post("/locations/" + first["uid"] + "/delete", headers=h).status_code == 302
    assert locations.get(first["uid"])
    manage(c, h, "archive", warehouse_id=1)
    assert c.post("/warehouse/select", headers=h, data={"warehouse_id": 1}).status_code == 403
    manage(c, h, "restore", warehouse_id=1)
    assert locations.get(first["uid"])


def test_explicit_grants_and_immediate_revocation(login):
    c, h = login()
    manage(c, h, "create", name="Segreto")
    db.upsert_article(Article("TEST1", "Non divulgare"))
    for role in ["reader", "writer"]:
        db.upsert_user(role, role, "", "local", "pass", role=role)
        uid = db.get_user_by_username(role)["id"]
        u, token = login(role, "pass")
        assert u.get("/api/articles").status_code == 403
        manage(c, h, "access", user_id=uid, warehouse_id=[2])
        assert u.get("/api/articles?warehouse_id=1").json == {"items": []}
        assert "Default" not in u.get("/").text
        assert u.post("/warehouse/select", headers=token, data=dict(warehouse_id=1)).status_code == 403
        assert u.post(ADMIN, headers=token, data=dict(action="create", name="No")).status_code == 302
        assert len(fetchall("SELECT id FROM warehouses")) == 2
        r = u.post(MANUAL, headers=token, json=dict(name="X", barcode="X" + role, warehouse_id=1))
        assert r.status_code == (200 if role == "writer" else 403)
        if role == "writer":
            assert not db.get_article("Xwriter") and r.json["article"]["warehouse_id"] == 2
        manage(c, h, "access", user_id=uid, warehouse_id=[1, 2])
        assert "Default" in u.get("/").text
        manage(c, h, "access", user_id=uid, warehouse_id=[1])
        assert u.post(MANUAL, headers=token, json=dict(name="X", barcode="REVOKED")).status_code == 403
        assert not db.get_article("REVOKED")
        manage(c, h, "access", user_id=uid)
        assert u.get("/api/articles").status_code == 403


def test_catalogue_reuse_isolates_stock_documents_and_edits(login, tmp_path, new_schema, monkeypatch):
    c, h = login()
    db.upsert_article(Article("SKU001", "Sensore", "Acme", description="Scheda", price="28"), quantity=6)
    bid = db.list_article_batches("SKU001")[0]["id"]
    assert (
        c.post(
            f"/batches/{bid}/documents",
            headers=h,
            data={"document": (io.BytesIO(b"%PDF-1.6 fake"), "Privato.pdf")},
        ).status_code
        == 302
    )
    doc = fetchone("SELECT id FROM batch_documents")["id"]
    url = f"/batches/{bid}/documents/{doc}"
    assert c.get(url).status_code == 200
    manage(c, h, "create", name="Altro")
    manage(c, h, "create", name="Terzo")
    h = switch(c, h, 2)
    assert c.get(url).status_code == 404
    assert c.get(f"/batches/{bid}/qr.svg").status_code == 404
    assert c.post(f"/api/batches/{bid}", headers=h, json=dict(quantity=99)).status_code == 404
    for target in ["/inventory", "/statistics", "/documents", "/api/articles?q=Sensore"]:
        page = c.get(target)
        assert page.status_code == 200 and "Sensore" not in page.text and "Privato.pdf" not in page.text
    data = dict(barcode="SKU-001", name="Altro nome", quantity=2)
    result = c.post(MANUAL, headers=h, json=data)
    chosen = answer(result, h)
    assert c.get("/api/articles").json["items"] == []
    resp = c.post(MANUAL, headers=chosen, json=data)
    assert resp.status_code == 200, resp.text[:200]
    a = resp.json["article"]
    assert a["name"] == "Sensore" and a["description"] == "Scheda" and a["catalog_shared"]
    assert a["quantity"] == 2 and not a["price"] and len(a["batches"]) == 1
    assert a["batches"][0]["id"] != bid and not a["batches"][0]["documents"]
    assert db.get_article("SKU001")["quantity"] == 6
    assert len(fetchall("SELECT uid FROM catalog_cards")) == 1
    assert fetchone("SELECT count(*) AS n FROM articles WHERE description='' AND card_uid<>''")["n"] == 2
    h = switch(c, h, 3)
    result = c.post(MANUAL, headers={**chosen, **h}, json=data)
    assert (
        c.post(MANUAL, headers=answer(result, h, independent=True), json=data).json["article"]["name"]
        == "Altro nome"
    )
    with build_full_backup() as archive:
        target = tmp_path / "restored"
        assert stage_backup(archive, target)["articles"] == 3
        with zipfile.ZipFile(archive) as zf:
            rows = json.loads(zf.read("exports/articles.json"))
            assert [(r["warehouse_id"], r["quantity"]) for r in rows] == [(1, 6), (2, 2), (3, 2)]
        if database_backend() == "postgresql":
            monkeypatch.setenv("SO_DATABASE_URL", new_schema())
            restore_postgres(archive)
        else:
            monkeypatch.setenv("SO_DB_PATH", str(target / "database/store_organizer.sqlite3"))
    db.init_db()
    with maintenance_scope(2):
        assert db.get_article("SKU001")["name"] == "Sensore"
        db.update_article_details("SKU001", "Versione locale")
        assert db.get_article("SKU001")["brand"] == "Acme"
    assert db.get_article("SKU001")["name"] == "Sensore"
    assert db.get_article("SKU001")["batches"][0]["documents"][0]["id"] == doc


def test_csv_rollback_and_reader_reuse(login):
    c, h = login()
    db.upsert_article(Article("1234567890128", "Tester"))
    manage(c, h, "create", name="Altro")
    h = switch(c, h, 2)
    data = "barcode,name\nOTHER,Diverso\n1234567890128,Nuovo\n"
    r = c.post("/api/import/csv", headers=h, data=data, content_type="text/csv")
    answer(r, h)
    assert c.get("/api/articles").json["items"] == []
    path = "/api/product-code"
    form = {"code": "1234567890128"}
    r = c.post(path, headers=h, data=form)
    shared = c.post(path, headers=answer(r, h), data=form)
    assert shared.json["article"]["name"] == "Tester"
    assert shared.json["article"]["quantity"] == 0 and not shared.json["article"]["batches"]


def test_assigned_writer_sees_only_exact_catalog_match(login, tmp_path):
    from app.plugins.workshop import store

    admin, headers = login()
    manage(admin, headers, "create", name="Nord")
    db.upsert_user("team", "Team", "", "local", "pass", role="writer", warehouse_ids=[2])
    photo = "/uploads/article-images/part.jpg"
    folder = tmp_path / "uploads" / "article_images"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "part.jpg").write_bytes(b"fixture")
    db.upsert_article(
        Article("PN750", "Scheda comune", image_url=photo, description="Specifiche"), quantity=12
    )
    secret = locations.save(locations.fields("Armadio riservato"))
    store.put("spatial", "main", {"revision": 7, "plan": {"rooms": ["Riservato"]}})
    assert admin.get(photo).status_code == 200
    writer, h = login("team", "pass")
    assert writer.get(photo).status_code == 404
    assert writer.get("/api/print-labels/search?kind=location&q=armadio").json == []
    assert writer.get("/api/print-labels/search?kind=article&q=PN75").json == []
    assert (
        writer.post(MANUAL, headers=h, json=dict(barcode="ALT", name="ALT", image_url=photo)).status_code
        == 400
    )
    assert writer.post(
        MANUAL, headers=h, json=dict(barcode="ALT", name="ALT", quantity=1, location_id=secret["uid"])
    ).status_code in (400, 409)
    data = dict(barcode="pn-750", name="X")
    r = writer.post(MANUAL, headers=h, json=data)
    chosen = answer(r, h)
    assert "Default" not in r.text and "Specifiche" not in r.text and photo not in r.text
    db.update_article_details("PN750", "Scheda aggiornata", "Specifiche", photo)
    stale = writer.post(MANUAL, headers=chosen, json=data)
    assert stale.status_code == 409
    assert writer.post(MANUAL, headers=answer(stale, h), json=data).status_code == 200
    assert writer.get(photo).status_code == 200
    with maintenance_scope(2):
        assert not store.read("spatial", "main")
        assert db.delete_article("pn750")
    assert writer.get(photo).status_code == 404 and admin.get(photo).status_code == 200
    assert db.get_article("PN750")["quantity"] == 12
