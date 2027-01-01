"""Browser preferences, inventory snapshots and category identities across upgrades."""
from types import SimpleNamespace
import re

from app import db, reports
from app.catalog import Article
from app.inventree_inventory import _category_chain
from app.plugins import languages


def test_language_packs_and_browser_preferences(app, login):
    packs = languages.plugins()
    assert {"it", "en", "fr", "de"} <= packs.keys()
    for pack in packs.values():
        for group in ("messages", "client"):
            assert pack[group].keys() == packs["it"][group].keys()
            for source, value in pack[group].items():
                assert value.strip()
                assert sorted(re.findall(r"{[^{}]*}", source)) == sorted(re.findall(r"{[^{}]*}", value))
    client, headers = login()
    for tag, title in [("fr-CA,de;q=0.5","Vue d’ensemble"), ("en-GB","Overview"),
                       ("de-AT","Übersicht"), ("it-CH","Panoramica"), ("es","Panoramica")]:
        language = tag[:2] if tag != "es" else "it"
        response = client.get("/", headers={"Accept-Language":tag})
        assert response.headers["Content-Language"] == language
        assert f'<h1>{title}</h1>' in response.get_data(as_text=True)
        assert f'<html lang="{language}">' in response.get_data(as_text=True)
    assert client.post("/language", data={"language":"fr"}).status_code == 400
    assert client.post("/language", headers=headers, data={"language":"xx"}).status_code == 400
    changed = client.post("/language", headers=headers, data={"language":"de", "next":"//outside.test"})
    assert changed.status_code == 303 and changed.location == "/"
    assert client.get("/articles").headers["Content-Language"] == "de"
    assert app.test_client().get("/login").headers["Content-Language"] == "it"
    client.post("/language", headers=headers, data={"language":"default"})
    assert client.get("/", headers={"Accept-Language":"fr"}).headers["Content-Language"] == "fr"


def test_language_install_enable_default_and_last_plugin(app, login):
    client, headers = login()

    def change(code, op, **extra):
        return client.post("/admin/plugins", headers=headers,
                           data={"key":"language."+code, "op":op, **extra})

    assert change("default", "default", default="de").status_code == 302
    assert app.test_client().get("/login", headers={"Accept-Language":"fr"}).headers["Content-Language"] == "de"
    assert change("de","disable").status_code == 302
    assert languages.settings().default == "auto"
    assert change("default","default",default="de").status_code == 400
    assert change("fr","remove").status_code == 400
    assert change("fr","remove",confirm=1).status_code == 302
    assert change("fr","enable").status_code == 400
    assert change("it","disable").status_code == 302
    page = client.get("/admin/plugins").get_data(as_text=True)
    assert 'id="ui-choice"' not in page and 'name="default"' in page and 'Default language' in page
    assert change("en","disable").status_code == 409
    assert change("en","remove",confirm=1).status_code == 409
    assert change("fr","install").status_code == 302
    assert 'id="ui-choice"' not in client.get("/").get_data(as_text=True)
    assert change("fr","enable").status_code == 302
    assert 'id="ui-choice"' in client.get("/").get_data(as_text=True)


def test_scoped_categories_and_editing_existing_article(login):
    client, h = login()

    def create(**kw):
        return client.post("/api/categories", headers=h, json=kw)

    a, b = [create(name=n).json["category_id"] for n in ("Ricambi","Nuovi")]
    x, y = [create(name="Relè", parent_id=p).json["category_id"] for p in (a,b)]
    assert x != y
    assert create(name="NUOVI").status_code == 409
    assert create(name="RELÈ", parent_id=a).status_code == 409
    assert create(id=x, name="Relè", parent_id=b).status_code == 409
    manual = "/api/articles/manual"
    row = dict(name="Articoli", barcode="AMB11", category="Relè", quantity=5)
    response = client.post(manual, headers={**h, "Accept-Language":"en"}, json=row)
    assert response.status_code == 409 and "full path" in response.json["error"]
    assert db.get_article("AMB11") is None
    assert client.post(manual, headers=h, json=dict(row,category="Ricambi / Relè")).status_code == 200
    assert db.get_article_category_ids("AMB11") == [x]
    assert client.post(manual, headers=h, json=dict(row,barcode="OK11",category_id=y)).status_code == 200
    assert db.get_article_category_ids("OK11") == [y]
    edited = "/articles/AMB11"
    html = client.get(edited,headers={"Accept-Language":"de"}).get_data(as_text=True)
    assert "Kategorien bearbeiten" in html and "Ricambi / Relè" in html and "Nuovi / Relè" in html
    assert "Articoli" in html
    for cat_id, label in ((a, "Ricambi"), (b, "Nuovi"), (x, "Ricambi / Relè"), (y, "Nuovi / Relè")):
        assert f'data-category-id="{cat_id}" label="{label}"' in html
    path = edited+"/categories"
    assert client.post(path,data=dict(previous=x,category_ids=[y])).status_code == 400
    assert client.post(path, headers=h, data=dict(previous=x,category_ids=[x,y])).status_code == 303
    assert db.get_article_category_ids("AMB11") == [x,y]
    for previous, ids in [(str(x),[x]),(f"{x},{y}",[]),(f"{x},{y}",[x,99999])]:
        client.post(path, headers=h,data=dict(previous=previous,category_ids=ids))
        assert db.get_article_category_ids("AMB11") == [x,y]
    client.post(path, headers=h, data=dict(previous=f"{x},{y}",category_ids=[y]))
    assert db.get_article_category_ids("AMB11") == [y]
    assert create(id=x, parent_id=a, name="Altro").status_code == 200
    assert db.get_article("AMB11")["category"] == "Relè"
    assert client.delete(f"/api/categories/{a}",headers=h).status_code == 200
    assert db.get_article("AMB11")["quantity"] == 5
    assert db.get_article("AMB11")["categories"][0]["path"] == "Nuovi / Relè"
    db.upsert_user("observer","Observer","","local",password="observer",role="reader", warehouse_ids=[1])
    reader, rh = login("observer","observer")
    assert b'id="edit-categories"' not in reader.get(edited).data
    reader.post(path,headers=rh,data=dict(previous=y,category_ids=[b]))
    reader.post("/admin/plugins",headers=rh,data={"key":"language.en","op":"disable"})
    assert db.get_article_category_ids("AMB11") == [y]
    assert "en" in languages.settings().active


def test_old_unique_index_migration_and_inventree_paths(app):
    item = Article(barcode="MIGRATE11", name="Unit", category="Relè", brand="", provenance="")
    db.upsert_article(item)
    first, = db.get_article_category_ids("MIGRATE11")
    with db.transaction():
        db.execute("DROP INDEX categories_siblings")
        if db.database_backend() == "postgresql":
            db.execute("ALTER TABLE categories ADD CONSTRAINT categories_name_key UNIQUE (name)")
        else:
            db.execute("""CREATE TABLE previous_categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL, description TEXT, color TEXT,
                parent_id INTEGER, created_at TIMESTAMP, updated_at TIMESTAMP)""")
            db.execute("INSERT INTO previous_categories SELECT id,name,description,color,parent_id,created_at,updated_at FROM categories")
            db.execute("DROP TABLE categories")
            db.execute("ALTER TABLE previous_categories RENAME TO categories")
            db.execute("UPDATE sqlite_sequence SET seq=4321 WHERE name='categories'")
    db.init_db()
    paths = []
    for name in ("Est","Ovest"):
        entry = SimpleNamespace(article=item, metadata={"hierarchy":[name,"Relè"]})
        leaf = _category_chain(entry)
        assert leaf == _category_chain(entry)
        assert db.get_category(leaf)["path"] == name+" / Relè"
        paths.append(leaf)
    db.init_db()
    assert len(set(paths+[first])) == 3
    assert db.get_article_category_ids(item.barcode) == [first]
    if db.database_backend() == "sqlite":
        assert min(paths) > 4321


def test_overview_balances_links_and_empty_state(login):
    client, h = login()
    assert "Il magazzino è vuoto" in client.get("/").get_data(as_text=True)
    assert b'id="query"' in client.get("/articles").data
    assert b'id="query"' in client.get("/?category_page=2").data
    db.upsert_article(Article(barcode="OV11",name="A",brand="",category="Parts",provenance=""))
    db.assign_article_categories("OV11",[db.ensure_category("Parts"),db.ensure_category("Tools")])
    lot = db.create_article_batch("OV11",9,purchase_unit_price="2.00",purchase_currency="EUR")
    db.update_article_batch(lot["id"],6)
    db.create_article_batch("OV11",1,purchase_unit_price="3.00",purchase_currency="USD")
    db.upsert_article(Article(barcode="EMPTY11",name="B",brand="",category="Parts",provenance=""))
    result = reports.overview_metrics()
    assert result["count"] == 2 and result["totals"]["units"] == 7 and result["totals"]["empty"] == 1
    assert len(result["days"]) == 7 and result["received"] == 10 and result["issued"] == 3
    assert result["values"] == [("EUR",12),("USD",3)]
    assert result["alerts"][0]["barcode"] == "EMPTY11"
    html = client.get("/").get_data(as_text=True)
    assert 'href="/inventory?stock=empty"' in html
    assert 'href="/articles/EMPTY11"' in html
    assert '12.00 EUR' in html and '3.00 USD' in html
