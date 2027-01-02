import io
import pytest

from app import db, locations, maintenance, stock_codes
from app.catalog import Article
from app.inventree_inventory import fingerprint
from app.plugins.workshop import movement, services, store, supply, search


@pytest.fixture
def shop(login):
    c, h = login()
    for name in store.MODULES:
        store.change(name, "enable", "")
    a, b = [
        locations.save(locations.fields(k, n))["uid"]
        for k, n in (("A3", "Laboratorio"), ("B1", "Deposito"))
    ]
    for code, title in [
        ("RL012", "Relè 12 V DC · 10 A"),
        ("RL024", "Relè 24 V DC"),
        ("C1", "Condensatore 0.1 mF 25 V"),
    ]:
        db.upsert_article(Article(code, title, category="Componenti"))
    x = db.create_article_batch(
        "RL012",
        8,
        "2026-03-04",
        "S02\nS03",
        location_id=a,
        purchase_unit_price="1.20",
        purchase_currency="EUR",
        purchase_url="https://docs.invalid/order",
    )
    y = db.create_article_batch("RL012", 2, location_id=b)
    z = db.create_article_batch("C1", 12, location_id=a, purchase_unit_price="2.50")

    def post(name, op, expected=303, **values):
        r = c.post("/work/" + name, headers=h, data=dict(action=op, **values))
        assert r.status_code == expected, r.get_data(as_text=True)[:1700]
        return r

    return c, h, post, a, b, x, y, z


def test_access_and_lifecycle(login):
    c, h = login()
    path = "/work/voice"
    assert c.get(path).status_code == 403

    def change(op):
        return c.post("/admin/plugins", headers=h, data=dict(key="work.voice", op=op, confirm="1"))

    for op in ("remove", "install", "enable"):
        assert change(op).status_code == 302
    assert "microphone=(self)" in c.get(path).headers["Permissions-Policy"]
    assert "microphone=()" in c.get("/articles").headers["Permissions-Policy"]
    assert c.post(path, data=dict(action="search")).status_code == 400
    db.upsert_user("observer", "Observer", "", "local", password="observer", role="reader", warehouse_ids=[1])
    reader, rh = login("observer", "observer")
    assert reader.post(path, headers=rh, data=dict(action="aliases")).status_code == 403
    assert change("disable").status_code == 302
    assert c.post("/api/work/transcribe", headers=h).status_code == 403


def test_all_pages_and_lookup(shop):
    c, h, post, a, b, x, y, z = shop
    for name in [*store.MODULES]:
        for lang in ("it", "en", "fr", "de"):
            r = c.get("/work/" + name + "?code=RL012", headers={"Accept-Language": lang})
            assert r.status_code == 200, (name, r.data[:600])
    for url in ("/work", "/admin/plugins", "/articles", "/articles/RL012", "/locations/" + a, "/"):
        assert c.get(url).status_code == 200
    assert "Relè 12" in post("voice", "search", 200, q="Dove sono i relè da 12 volt?").text
    assert c.post("/api/work/scan", headers=h, data={"code": "S02"}).json["owners"] == ["RL012"]


def test_mixed_queries_and_ambiguity(shop):
    c, h, post, a, b, x, y, z = shop

    def run(q, **extra):
        return search.search(dict(q=q, **extra), store.MODULES)

    (r,) = run("Dove sono i relè da 12 volt?")["results"]
    assert (r["qty"], r["total"]) == (10, 10)
    (r,) = run("Quanti ne ho in laboratorio?", context="RL012")["results"]
    assert (r["qty"], r["total"]) == (8, 10)
    assert run("Trova il seriale esse zero due")["results"][0]["code"] == "RL012"
    (r,) = run("condensatori 100 µF almeno 25 V")["results"]
    assert r["code"] == "C1"
    assert not run("condensatori 100 µF almeno 50 V")["results"]
    assert run("commutare carico", semantic="1")["results"][0]["code"].startswith("RL")
    assert search.matches_field("1 MΩ", "=", "1000 kΩ")
    assert not search.matches_field("1 mΩ", "=", "1 MΩ")
    assert search.matches_field("quattro k sette", "=", "4700 Ω")
    category = db.get_article("C1")["category_ids"][0]
    post("spec", "fields", category=category, fields="diametro = cm")
    post("spec", "attributes", code="C1", fields="diametro = 0.8")
    assert store.read("spec", "C1")["diametro"] == "0.8 cm"
    (r,) = run("", field="diametro", operator=">=", value="8 mm")["results"]
    assert r["code"] == "C1"
    locations.save(locations.fields("A3", "Officina"))
    assert len(run("Cosa c’è nel cassetto a tre?")["ambiguous"]) == 2


@pytest.mark.parametrize("kind", ["use", "loans"])
def test_assign_return_and_conflicts(shop, kind):
    c, h, post, a, b, x, y, z = shop
    payload = dict(
        lot=x["id"],
        revision=movement.revision(x),
        serial=["S02", "S03"],
        qty="2",
        owner="Banco",
        due="2099-12-01",
    )
    post(kind, "assign", 400, **payload)
    post(kind, "assign", confirm="1", **payload)
    assert db.get_article("RL012")["quantity"] == 8
    post(kind, "assign", 409, confirm="1", **payload)
    with pytest.raises(stock_codes.Conflict):
        db.create_article_batch("RL012", 1, serial_numbers="s02")
    with pytest.raises(ValueError):
        store.change(kind, "disable", "")
    found = search.search({"q": "Trova il seriale esse zero due"}, store.MODULES)["results"]
    assert found[0]["assignment"] == {"kind": kind, "owner": "Banco"} and not found[0]["places"]
    assert not search.search({"q": "seriale S02", "available": "1"}, store.MODULES)["results"]
    if kind == "use":
        assert db.list_articles("S02")[0]["barcode"] == "RL012"
        assert "In uso" in stock_codes.matches("S02")[0]["fields"]
        assert "Banco" in c.get("/articles/RL012").text
    for i, serial in enumerate(("S02", "S03")):
        ((ref, entry),) = store.records(kind + "_active").items()
        assert c.get("/work/" + kind).status_code == 200
        args = dict(confirm="1", ref=ref, revision=fingerprint(entry), location=b, qty=1, serial=serial)
        post(kind, "return", **args)
        post(kind, "return", 409, **args)
        assert db.get_article("RL012")["quantity"] == 9 + i
        batch = next(r for r in db.list_article_batches("RL012") if r["serial_numbers"] == serial)
        assert batch["location_id"] == b and batch["purchase_url"] == x["purchase_url"]
    assert not store.records("lent")
    store.change(kind, "disable", "")


def test_count_resume_zero_unchanged_vs_stale(shop):
    c, h, post, a, b, x, y, z = shop
    post("count", "start", scan="STORE-ORGANIZER-LOCATION:" + a)

    def state():
        ((ref, s),) = store.records("count").items()
        assert c.get("/work/count?ref=" + ref).status_code == 200
        return dict(ref=ref, revision=fingerprint(s), confirm=1)

    post("count", "finish", 400, **state())
    values = {
        "qty_" + str(x["id"]): "0",
        "out_" + str(x["id"]): ["S02", "S03"],
        "qty_" + str(z["id"]): "13",
    }
    post("count", "save", 400, **state(), **values, **{"seen_" + str(x["id"]): "S02"})
    post("count", "save", **state(), **values)
    assert db.get_article("C1")["quantity"] == 12
    db.create_article_batch("C1", 1, location_id=a)
    post("count", "finish", 409, **state(), **values)
    assert db.get_article("RL012")["quantity"] == 10
    post("count", "cancel", **state())
    post("count", "start", location=b)
    post("count", "finish", **state(), **{"qty_" + str(y["id"]): 0})
    assert db.get_article("RL012")["quantity"] == 8


def test_kicad_reserve_atomic_pick(shop):
    c, h, post, a, b, x, y, z = shop
    post("kits", "create", namex="bad", expected=400, lines="BAD;2")
    response = c.post(
        "/work/kits",
        headers=h,
        data=dict(
            action="create",
            name="R",
            units=4,
            file=(io.BytesIO(b"Reference,Qty,MPN\nR,2,RL012\nC,3,C1"), "kicad.csv"),
        ),
    )
    assert response.status_code == 303

    def state():
        ((ref, s),) = store.records("project").items()
        assert c.get("/work/kits?ref=" + ref).status_code == 200
        return dict(ref=ref, revision=fingerprint(s), confirm=1)

    assert "Kit realizzabili" in c.get(response.location).text
    post("kits", "reserve", **state())
    with pytest.raises(stock_codes.Conflict):
        db.update_article_batch(z["id"], 4)
    values = {"qty_" + str(batch["id"]): batch["quantity"] for batch in (x, z)}
    values.update({"rev_" + str(batch["id"]): movement.revision(batch) for batch in (x, z)})
    post("kits", "consume", 400, **state(), **values)
    assert store.held("C1") == 12 and db.get_article("C1")["quantity"] == 12
    values["serial_" + str(x["id"])] = ["S02", "S03"]
    post("kits", "consume", **state(), **values)
    assert store.held("RL012") == 0 and db.get_article("RL012")["quantity"] == 2
    assert c.get(response.location).status_code == 200


def test_orders_documents_warranty_and_prices(shop):
    c, h, post, a, b, x, y, z = shop
    post("orders", "rule", code="C1", minimum=15, target=20, pack=5, lead=3, ordered=1)
    assert list(supply.orders())[0]["amount"] == 10
    post("invoice", "read", 200, file=(io.BytesIO(b"C1 5 1.30 L1"), "doc.csv"))
    assert supply.suggest("C1 5 1.30 L1") == "C1;5;1.30;L1"
    body = dict(
        reference="Acme 2027/01",
        lines="C1;5;1.30;L1",
        date=movement.today(),
        currency="EUR",
        location=b,
        confirm=1,
    )
    post("invoice", "receive", **body)
    post("invoice", "receive", 400, **body)
    assert db.get_article("C1")["quantity"] == 17
    post("warranty", "warranty", lot=z["id"], revision=movement.revision(z), due=movement.today())
    assert supply.alerts({"warranty"}) and c.get("/work/warranty").status_code == 200
    for supplier, price in (("A", "2.00"), ("B", "1.00"), ("B", "1.50")):
        post("prices", "offer", supplier=supplier, price=price, currency="EUR", code="C1")
    latest, history = supply.compare("C1")
    assert [o["price"] for o in latest] == ["1.50", "2.00"] and len(history) == 3


def test_services_and_map(shop, monkeypatch):
    c, h, post, a, b, x, y, z = shop
    calls = []
    monkeypatch.setenv("SO_VOICE_URL", "http://speech.invalid")

    def mock(service, suffix="", **kwargs):
        calls.append((service, suffix, kwargs))
        return {"text": "Relè 12 volt"}

    monkeypatch.setattr(services, "remote", mock)
    assert c.post(
        "/api/work/transcribe",
        headers=h,
        data=dict(file=(io.BytesIO(b"x" * 30), "clip.webm", "audio/webm")),
    ).json == {"text": "Relè 12 volt"}
    post("map", "grid", location=a, room="Lab", x=2, y=3)
    post("map", "grid", 400, location=b, room="Lab", x=2, y=3)
    assert "grid-area:3/2" in c.get("/work/map").text
    for target in ("light.shelf", "mqtt:room/led"):
        post("lights", "lamp", location=a, target=target)
        post("lights", "identify", location=a)
        store.put("timer", target, 0)
        services.switch_off()
        assert not store.records("timer")
    assert calls[-1][-1]["json"]["payload"] == "OFF"


def test_voice_command_only_prepares_drafts(shop):
    c, h, post, a, b, x, y, z = shop
    draft = post("voice", "search", 200, q="Sposta due condensatori al Deposito")
    assert (
        'name="suggested" value="2"' in draft.text
        and 'name="destination" value="' + b + '"' in draft.text
    )
    result = c.post(
        "/bulk",
        headers=h,
        data=dict(kind="article", selected="C1", action="transfer", destination=b, suggested=2),
    )
    assert f'value="{b}" selected' in result.text
    assert 'max="12" value="2"' in result.text
    assert "mode=dispatch" in post("voice", "search", 200, q="Scarica tre condensatori").text
    assert c.get("/reader?mode=dispatch&item=C1&amount=3").status_code == 200
    assert db.get_article("C1")["quantity"] == 12
    assert "RL012" in post("voice", "search", 200, q="Dove sono i relè da dodici volt?").text


def test_private_service_failures_and_disabled_access(shop, monkeypatch):
    c, h, post, a, b, x, y, z = shop
    store.change("voice", "disable", "")
    assert c.post("/api/work/transcribe", headers=h).status_code == 403
    assert "microphone=()" in c.get("/work/spec").headers["Permissions-Policy"]
    post("voice", "search", 403, q="RL012")
    monkeypatch.setenv("SO_EMBED_URL", "http://private.invalid")
    post("semantic", "search", 400, semantic="1", q="relay")

    def embeddings(service, **kwargs):
        return {
            "data": [
                dict(index=i, embedding=[1, 0] if "RL012" in t or i == 0 else [0, 1])
                for i, t in enumerate(kwargs["json"]["input"])
            ]
        }

    monkeypatch.setattr(search, "remote", embeddings)
    (row,) = search.search(dict(q="relay", semantic="1"), store.MODULES)["results"]
    assert row["code"] == "RL012"


def test_price_feed_notifications_and_late_rollbacks(shop, monkeypatch):
    c, h, post, a, b, x, y, z = shop
    post("orders", "rule", code="RL012", minimum=10, target=12, ordered=0, lead=0, pack=4)
    seen = []

    def mock(service, **kwargs):
        seen.append(service)
        return {"offers": [dict(code="RL012", price="0.50", currency="EUR", supplier="Test")]}

    for var in ("SO_PRICE_URL", "SO_ALERT_URL"):
        monkeypatch.setenv(var, "https://service.invalid")
    monkeypatch.setattr(services, "remote", mock)
    monkeypatch.setattr(supply, "remote", mock)
    for _ in range(2):
        services.scheduled(maintenance.now())
    assert seen == ["PRICE", "ALERT"]
    assert len(supply.compare("RL012")[1]) == 1
    post(
        "invoice",
        "receive",
        400,
        reference="Acme",
        lines="C1;1;2.0\nC1;2;err",
        date=movement.today(),
        location=b,
        currency="EUR",
        confirm="1",
    )
    assert db.get_article("C1")["quantity"] == 12
    assert not store.records("receipt")


def test_voice_install_integrity_and_audio_limit(shop, monkeypatch):
    from app.plugins.workshop import voice

    c, h, post, a, b, x, y, z = shop

    class Download:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def raise_for_status(self):
            pass

        def iter_content(self, n):
            yield b"bad"

    monkeypatch.setattr(voice.requests, "get", lambda *a, **kw: Download())
    post("voice", "install_model", 400, model="base")
    assert not list(voice.directory().iterdir())
    post("voice", "install_model", 400, model="../private")
    assert (
        c.post(
            "/api/work/transcribe", headers=h, data={"file": (io.BytesIO(b"x" * 4000001), "noise.wav")}
        ).status_code
        == 400
    )


def test_count_permissions_and_cross_module_guard(shop, login):
    c, h, post, a, b, x, y, z = shop
    db.upsert_user("other", "Other", "", "local", password="other", role="writer", warehouse_ids=[1])
    other, oh = login("other", "other")
    post("count", "start", location=a)
    ((ref, s),) = store.records("count").items()
    response = other.post(
        "/work/count",
        headers=oh,
        data=dict(action="finish", ref=ref, revision=fingerprint(s), confirm="1"),
    )
    assert response.status_code == 409
    post("use", "assign", lot=y["id"], revision=movement.revision(y), qty=2, owner="Optics", confirm=1)
    assert db.get_article("RL012")["quantity"] == 8
    with pytest.raises(stock_codes.Conflict):
        store.move_identity("RL012", "other")
    with pytest.raises(ValueError):
        store.change("use", "remove", "1")


def test_contact_suggestions_files_rename_forget(shop, login):
    c, h, post, a, b, x, y, z = shop

    def pick(kind, q):
        return c.post("/api/work/pick", headers=h, data=dict(kind=kind, q=q)).json["items"]

    assert {row["key"] for row in pick("article", "Relè")} == {"RL012", "RL024"}
    assert pick("article", "%") == []
    post("loans", "assign", confirm=1, owner="Lab", contact_email="desk@example.org",
         contact_reference="B423", lot=x["id"], revision=movement.revision(x), qty=1,
         serial="S02", due="2099-12-01", attachment=(io.BytesIO(b"%PDF-1.6"), "document.pdf"))
    key = pick("contact", "B423")[0]["key"]
    assert store.read("contact", key)["email"] == "desk@example.org"
    post("use", "assign", confirm=1, owner="Lab", contact=key, lot=z["id"],
         revision=movement.revision(z), qty=2)
    assert c.post("/work/kits", headers=h, data=dict(action="create", name="Lab", contact=key, units=1, lines="C1;1")).status_code == 303
    assert len(store.records("contact")) == 1
    url = "/work/contacts/" + key
    assert c.get("/work/contacts/").status_code == 200 and "B423" in c.get(url).text
    info = store.read("contact", key)
    file = url + "/files/" + next(iter(info["files"]))
    assert c.get(file).data == b"%PDF-1.6"
    original = fingerprint(info)
    edit = dict(action="save_contact", revision=original, owner="Officina", confirm=1)
    assert c.post(url, headers=h, data=edit).status_code == 303
    assert c.post(url, headers=h, data=edit).status_code == 409
    assert next(iter(store.records("use_active").values()))["owner"] == "Officina"
    assert next(iter(store.records("project").values()))["name"] == "Officina"
    db.upsert_user("readcontact", "Read", "", "local", password="readcontact", role="reader", warehouse_ids=[1])
    reader, rh = login("readcontact", "readcontact")
    assert reader.get(file).status_code == 403
    assert reader.post("/api/work/pick", headers=rh, data=dict(kind="contact", q="Off")).status_code == 403
    forget = dict(action="forget", revision=fingerprint(store.read("contact", key)), confirm=1)
    assert c.post(url, headers=h, data=forget).status_code == 303
    assert c.get(file).status_code == 404 and not store.records("contact_file")
    for kind in ("loans_active", "loans_log", "use_active", "use_log", "project"):
        assert not any(e.get("contact") or e.get("owner") for e in store.records(kind).values())
    assert db.get_article("C1")["quantity"] == 10


def test_personal_tool_order(login):
    c, h = login()
    for name in ('map', 'mapper', 'loans', 'geometry'):
        store.change(name, 'enable', '')
    original = ['loans', 'map', 'mapper']
    changed = ['map', 'mapper', 'loans']
    path = '/api/work/order'
    body = dict(previous=original, order=changed)
    assert c.post(path, json=body).status_code == 400
    for keys in (['map'], ['map','map','mapper'], ['map','loans','geometry'], [None,{},'mapper']):
        assert c.post(path, headers=h, json=dict(body, order=keys)).status_code == 400
    assert c.post(path, headers=h, json=body).json['order'] == changed
    assert c.post(path, headers=h, json=body).status_code == 409
    def order(client):
        import re
        return re.findall('data-tool="([a-z]+)"', client.get('/work').text)
    assert order(c) == changed
    store.change('mapper', 'disable', '')
    assert order(c) == ['map', 'loans']
    store.change('mapper', 'enable', '')
    db.upsert_user('reader26', 'Reader', '', 'local', password='reader26', role='reader', warehouse_ids=[1])
    other, headers = login('reader26','reader26')
    assert order(other) == ['map','mapper']
    assert other.post(path, headers=headers, json=dict(previous=order(other), order=['mapper','map'])).status_code == 200
    assert order(other) == ['mapper','map'] and order(c) == changed
