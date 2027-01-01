"""Stock and local identifier regression tests on SQLite and PostgreSQL."""
import re

import pytest

from app import db, locations, stock_codes
from app.backup import build_full_backup
from app.restore_postgres import restore_postgres


def revision(client, path):
    return re.search(r'name="revision" value="([^"]+)"', client.get(path).text)[1]


def test_local_conflicts_and_code_edits(login):
    client, headers = login()

    def scan(value):
        return client.post("/api/reader", headers=headers, data=dict(code=value))

    part = dict(name="Motore", barcode="B01TEST001", item_barcode="000023", pn_barcode="MX/00-1",
                shared_url="https://shop.invalid/p", shared_ids='{"MPN":"ORDER-7"}',
                batch_code="CT-9", serial_numbers="S-01", quantity=2)
    result = client.post("/api/articles/manual", headers=headers, data=part)
    assert result.status_code == 200 and result.json["article"]["item_barcode"] == "000023"
    for value in ("B01TEST001", "000023", "mx/00-1", "ORDER-7", "CT-9", "s-01"):
        assert scan(value).json["target"] == "/articles/B01TEST001"
        assert client.get("/api/articles/" + value).json["article"]["barcode"] == "B01TEST001"
        assert db.list_articles(value)
    assert scan("S-0").status_code == 404
    assert client.post("/api/articles/manual", headers=headers,
                       json=dict(name="Altro", barcode="B01TEST002", item_barcode="B01TEST001",
                                 pn_barcode="MX/00-1")).status_code == 200
    for response in (scan("MX/00-1"), scan("B01TEST001"), client.post("/api/articles/MX/00-1", headers=headers)):
        assert response.status_code == 409 and "target" not in response.json
        assert {r["barcode"] for r in response.json["matches"]} == {"B01TEST001","B01TEST002"}
    assert scan("SOA:B01TEST001").json["target"] == "/articles/B01TEST001"
    assert client.post("/articles/B01TEST002/update", headers=headers,
                       data=dict(name="Altro", item_barcode="", pn_barcode="B01TEST002")).status_code == 302
    assert len(stock_codes.matches("B01TEST002")) == 1
    assert scan("MX/00-1").json["target"] == "/articles/B01TEST001"
    duplicate = client.post("/api/articles/manual", headers=headers, json=dict(name="Errore", barcode="000023"))
    assert duplicate.status_code == 409 and len(db.list_articles()) == 2


def test_serial_conflicts_and_multi_lot_rollback(login):
    client, headers = login()
    body = dict(barcode="SO10", name="Parti", quantity=2)
    for value in ("a\nA", "A\nB\nC"):
        assert client.post("/api/articles/manual", headers=headers,
                           json=dict(body, serial_numbers=value)).status_code == 409
        assert db.get_article("SO10") is None
    assert client.post("/api/articles/manual", headers=headers,
                       json=dict(body, serial_numbers=" A\r\n B ")).status_code == 200
    client.post("/articles/SO10/batches", headers=headers, data=dict(quantity=2, serial_numbers="b"))
    assert len(db.list_article_batches("SO10")) == 1
    client.post("/articles/SO10/batches", headers=headers, data=dict(quantity=2, serial_numbers="C\nD"))
    first, second = db.list_article_batches("SO10")
    rev = revision(client, "/articles/SO10")
    f, s = first["id"], second["id"]
    one = first["serial_numbers"].splitlines()[0]
    two = second["serial_numbers"].splitlines()[0]
    data = {"revision":rev, f"batch_{f}":1, f"out_{f}":one, f"batch_{s}":1}
    client.post("/articles/SO10/stock", headers=headers, data=data)
    assert db.list_article_batches("SO10") == [first, second]
    data[f"out_{s}"] = two
    client.post("/articles/SO10/stock", headers=headers, data=data)
    assert db.get_article("SO10")["quantity"] == 2
    assert not stock_codes.matches(one) and not stock_codes.matches(two)
    path = f"/api/batches/{f}"
    stale = revision(client, "/articles/SO10")
    for value in (None, [], ["INESISTENTE"], [one, one]):
        assert client.post(path, headers=headers, json=dict(quantity=0, remove_serials=value)).status_code == 409
    assert client.post(path, headers=headers, json=dict(serial_numbers="SN-004")).status_code == 200
    client.post("/articles/SO10/stock", headers=headers,
                data={"revision":stale, f"batch_{f}":1, f"batch_{s}":3})
    assert db.get_article("SO10")["quantity"] == 2
    out = client.post(path, headers=headers, json=dict(quantity=0, remove_serials=["SN-004"]))
    assert out.json["article"]["quantity"] == 1 and not stock_codes.matches("SN-004")


def test_category_tree_inline_and_delete(login):
    client, headers = login()

    def create(**data):
        return client.post("/api/categories", headers=headers, json=data)

    root = create(name="Materiali").json["category_id"]
    child = create(name="Relè", parent_id=root, description="Elettromeccanici").json["category_id"]
    assert create(name="RELÈ", parent_id=root).status_code == 409
    assert create(id=root, name="Materiali", parent_id=child).status_code == 409
    assert create(id=child, name="Relè", parent_id=child).status_code == 409
    data = dict(name="Interruttore", barcode="TEST10", category_id=child, category="Relè")
    assert client.post("/api/articles/manual", headers=headers, json=data).status_code == 200
    assert db.get_category(child)["parent_id"] == root
    assert db.get_article_category_ids("TEST10") == [child]
    assert create(id=child, name="Relè DIN", parent_id=root).status_code == 200
    assert db.get_article("TEST10")["category"] == "Relè DIN"
    assert client.post("/api/articles/manual", headers=headers, json=dict(data, barcode="OTHER")).status_code == 409
    assert client.delete(f"/api/categories/{root}", headers=headers).status_code == 200
    assert db.get_category(child) is None
    assert db.get_article("TEST10")["category"] == "Senza categoria"
    assert len(db.get_article_category_ids("TEST10")) == 1


def test_first_receipt_location_and_existing_lot(login):
    client, headers = login()
    place = client.post("/api/locations", headers=headers, data=dict(name="Ripiano B",position="Lab")).json
    uid = place["uid"]
    for key in ("FIRST", "EMPTY"):
        client.post("/api/articles/manual", headers=headers, json=dict(name=key,barcode=key))
        data = dict(quantity=2, serial_numbers="01\n02", revision=revision(client, "/articles/"+key))
        if key == "FIRST":
            data["location_id"] = uid
        client.post(f"/articles/{key}/stock", headers=headers, data=data)
    lot = db.list_article_batches("FIRST")[0]
    assert lot["location_id"] == uid and lot["location"] == "Lab / Ripiano B"
    assert lot["location"] in client.get("/articles/FIRST").text
    other = db.list_article_batches("EMPTY")[0]
    assert not other["location_id"] and "Assegna ubicazione" in client.get("/articles/EMPTY").text
    result = client.post(f"/api/batches/{other['id']}", headers=headers, json=dict(location_id=uid)).json
    assert result["batch"]["serial_numbers"] == "01\n02" and result["batch"]["quantity"] == 2
    assert len(stock_codes.matches("01")) == 2
    client.post(f"/locations/{uid}/edit", headers=headers, data=dict(name="A", position="Piano 2"))
    client.post(f"/locations/{uid}/delete", headers=headers)
    assert locations.get(uid) and "Piano 2 / A" in client.get("/articles/FIRST").text
    assert db.list_article_batches("EMPTY")[0]["location"] == "Piano 2 / A"
    empty = client.post("/api/locations", headers=headers, data=dict(name="Vuota")).json["uid"]
    client.post(f"/locations/{empty}/delete", headers=headers)
    assert not locations.get(empty)


@pytest.mark.postgres_only
def test_restore_codes_and_place(login, new_schema, monkeypatch):
    client, headers = login()
    place = client.post("/api/locations", headers=headers, data=dict(name="Posto A")).json
    data = dict(name="Salvato", barcode="KEEP", item_barcode="00042", pn_barcode="PN:8",
                quantity=1, serial_numbers="S-91", location_id=place["uid"], purchase_url="https://docs.invalid/order/91")
    assert client.post("/api/articles/manual", headers=headers, json=data).status_code == 200
    with build_full_backup() as archive:
        monkeypatch.setenv("SO_DATABASE_URL", new_schema())
        restore_postgres(archive)
        db.init_db()
    for code in ("00042", "PN:8", "S-91"):
        assert stock_codes.matches(code)[0]["barcode"] == "KEEP"
    assert db.list_article_batches("KEEP")[0]["location"] == "Posto A"
    assert db.list_article_batches("KEEP")[0]["purchase_url"] == data["purchase_url"]
