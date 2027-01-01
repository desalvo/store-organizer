"""Bulk changes must apply the exact reviewed selection or change nothing."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from app import bulk, db, locations
from app.catalog import Article


def editor(client, headers, action, kind, selected):
    result = client.post("/bulk", data=dict(action=action, kind=kind, selected=selected), headers=headers)
    assert result.status_code == 200 and b'id="bulk-edit"' in result.data
    rows = bulk.prepare(action, kind, selected)["entries"]
    return [{k: row[k] for k in ("barcode", "revision", "id") if k in row} for row in rows]


def review(client, headers, body):
    response = client.post("/api/bulk/review", headers=headers, json=body)
    assert response.status_code == 200, response.data
    return dict(body, confirm=True, receipt=response.json["receipt"]), response.json["summary"]


def apply(client, headers, body):
    return client.post("/api/bulk/apply", headers=headers, json=body)


def test_categories_many_paths_and_confirmation(login):
    client, headers = login()
    left = db.ensure_category("Relè", db.ensure_category("Ricambi"))
    right = db.ensure_category("Relè", db.ensure_category("Nuovi"))
    extra = db.ensure_category("Banco")
    db.upsert_article(Article("K1", "Scheda <test>"), quantity=3, category_id=left)
    db.upsert_article(Article("K2", "Secondo"), quantity=1)
    original = db.get_article_category_ids("K2")
    items = editor(client, headers, "categories", "article", ["K1", "K2"])
    body = dict(action="categories", items=items, mode="add", categories=[right, extra])
    confirmed, summary = review(client, headers, body)
    assert "Ricambi / Relè" in summary and "Nuovi / Relè" in summary and "&lt;test&gt;" in summary
    assert apply(client, {}, confirmed).status_code == 400
    assert apply(client, headers, dict(confirmed, confirm=False)).status_code == 400
    assert apply(client, headers, dict(confirmed, receipt="bad")).status_code == 409
    assert apply(client, headers, dict(confirmed, categories=[extra])).status_code == 409
    assert apply(client, headers, dict(confirmed, items=items*2)).status_code == 400
    assert db.get_article_category_ids("K2") == original
    assert apply(client, headers, confirmed).json["changed"] == 2
    assert set(db.get_article_category_ids("K1")) == {left, right, extra}
    assert set(db.get_article_category_ids("K2")) == {right, extra}
    assert apply(client, headers, confirmed).status_code == 409
    for mode, ids, expected in [("remove", [extra], [{left, right}, {right}]),
                                ("replace", [left, extra], [{left, extra}]*2),
                                ("remove", [left, extra], [set(original)]*2)]:
        items = editor(client, headers, "categories", "article", ["K1", "K2"])
        data, _ = review(client, headers, dict(body, items=items, mode=mode, categories=ids))
        assert apply(client, headers, data).status_code == 200
        assert [set(db.get_article_category_ids(code)) for code in ("K1", "K2")] == expected
    assert db.get_article("K1")["quantity"] == 3


def batches():
    src = locations.save(locations.fields("A", "Officina"))
    dst = locations.save(locations.fields("B", "Officina"))
    db.upsert_article(Article("P11", "Pinza"))
    db.upsert_article(Article("P22", "Punta"))
    first = db.create_article_batch("P11", 5, "2026-03-20", "A1\nA2\nA3\nA4", "Note", "LOT1",
                                    "15.00", purchase_currency="EUR", location_id=src["uid"],
                                    purchase_url="https://docs.invalid/acquisto")
    second = db.create_article_batch("P22", 3, serial_numbers="B1\nB2\nB3")
    third = db.create_article_batch("P11", 7, location_id=src["uid"])
    return src, dst, [b["id"] for b in (first, second, third)]


def test_transfer_partial_serials_and_whole_lot(login):
    client, h = login()
    src, dst, ids = batches()
    for path in ("/articles", "/articles?view=grid", "/inventory", "/articles/P11", "/locations/"+src["uid"]):
        assert b'id="bulk-selection"' in client.get(path).data
    expanded = editor(client, h, "transfer", "article", ["P11", "P22"])
    assert {row["id"] for row in expanded} == set(ids)
    items = editor(client, h, "transfer", "lot", list(map(str, ids)))
    for row, qty, serials in zip(items, [3, 3, 1], [["A2", "A4"], [], []]):
        row.update(amount=qty, serials=serials)
    data = dict(action="transfer", items=items, destination=dst["uid"],
                scan="STORE-ORGANIZER-LOCATION:"+dst["uid"])
    reviewed, summary = review(client, h, data)
    assert "Officina / B" in summary and "B1, B2, B3" in summary
    assert apply(client, h, dict(reviewed, scan=src["uid"])).status_code == 409
    for amount, serials in [(6, []), (0, []), (True, []), (3, ["A1"]), (1, ["A3","A4"]),
                            (2, ["A2","A2"]), (3, ["A3","other"]), (5, ["A1"])]:
        invalid = [dict(items[0], amount=amount, serials=serials), *items[1:]]
        assert apply(client, h, dict(reviewed, items=invalid)).status_code == 400
    assert apply(client, h, dict(reviewed, items=items[:2])).status_code == 409
    assert db.get_article_batch(ids[0])["quantity"] == 5
    response = apply(client, h, reviewed)
    assert response.json == dict(total=7, changed=3)
    assert apply(client, h, reviewed).status_code == 409
    left, whole = (db.get_article_batch(i) for i in ids[:2])
    assert (left["location_id"], left["quantity"], left["serial_numbers"]) == (src["uid"],2,"A1\nA3")
    assert (whole["location_id"], whole["serial_numbers"]) == (dst["uid"], "B1\nB2\nB3")
    new = [b for b in db.list_article_batches("P11") if b["location_id"] == dst["uid"]]
    assert sorted(b["quantity"] for b in new) == [1,3]
    split = next(b for b in new if b["quantity"] == 3)
    assert split["serial_numbers"] == "A2\nA4" and split["transfer_path"].split() == [str(ids[0])]
    for field in ("purchase_unit_price", "purchase_currency", "batch_date", "batch_code", "purchase_url", "notes"):
        assert split[field] == left[field]
    assert db.get_article("P11")["quantity"] == 12 and db.get_article("P22")["quantity"] == 3
    assert len([r for r in db.list_audit_logs() if r["action"] == "batch_transfer"]) == 3


def test_stale_review_and_failed_second_move_rollback(login, monkeypatch):
    client, h = login()
    src, dst, ids = batches()
    rows = editor(client, h, "transfer", "lot", list(map(str, ids[:2])))
    items = [dict(row, amount=1, serials=[s]) for row, s in zip(rows, ["A2", "B1"])]
    body = dict(action="transfer", items=items, destination=dst["uid"])
    confirmed, _ = review(client, h, body)
    assert apply(client,h,dict(confirmed, destination=src["uid"])).status_code == 400
    locations.save(locations.fields("C", "Officina"), dst["uid"])
    assert apply(client, h, confirmed).status_code == 409
    confirmed, _ = review(client, h, body)
    transfer = db.transfer_batch

    def fail_second(bid, *args):
        if bid == ids[1]:
            raise LookupError
        return transfer(bid, *args)

    monkeypatch.setattr(db, "transfer_batch", fail_second)
    assert apply(client, h, confirmed).status_code == 409
    assert not any(r["action"] == "batch_transfer" for r in db.list_audit_logs())
    db.update_article_batch(ids[1], 3, serial_numbers="B1\nB2\nB4")
    assert apply(client, h, confirmed).status_code == 409
    assert db.get_article_batch(ids[0])["quantity"] == 5
    assert len(db.list_article_batches("P11")) == 2


def test_reader_cannot_change_selection(login):
    db.upsert_user("observer", "Observer", "", "local", "demo", role="reader", warehouse_ids=[1])
    client, h = login("observer", "demo")
    batches()
    assert b'id="bulk-selection"' not in client.get("/articles").data
    assert client.post("/bulk", data=dict(action="transfer", kind="article", selected="P11"), headers=h).status_code == 302
    for stage in ("review", "apply"):
        assert client.post("/api/bulk/"+stage, json={}, headers=h).status_code == 403


def test_search_category_ancestors_secondary_paths_and_locations(login):
    client, _ = login()
    src, _, ids = batches()
    parent = db.ensure_category("Élettronica")
    branch = db.ensure_category("Alimentazione", parent)
    relay = db.ensure_category("Relè", branch)
    duplicate = db.ensure_category("Relè", db.ensure_category("Accessori"))
    db.assign_article_categories("P11", [db.ensure_category("Banco"), relay])
    db.assign_article_categories("P22", [duplicate])
    db.upsert_article(Article("P33", "Officina / A"))
    db.execute("UPDATE article_batches SET location='obsolete' WHERE id=:id", {"id":ids[0]})

    def codes(term):
        return sorted(row["barcode"] for row in db.list_articles(term))

    for term in ("elettronica", "ELETTRONICA/Alimentazione/Rele", "categoria: Relè",
                 "category:rele", "kategorie:Relè", "catégorie:Relè"):
        assert codes(term) == (["P11","P22"] if ":" in term else ["P11"])
    assert codes("Officina / A") == ["P11", "P33"]
    assert codes("ubicazione:officina/A") == ["P11"]
    assert codes("ubicazione:obsolete") == []
    assert codes("categoria:Accessori") == ["P22"]
    assert codes("location:officina") == ["P11"]
    assert codes("categoria:nonpresente") == [] and codes("ubicazione:nonpresente") == []
    assert codes("P11") == ["P11"] and codes("B3") == ["P22"]
    assert db.list_articles("ubicazione:officina", min_quantity=13) == []
    assert client.get("/articles",query_string=dict(q="ubicazione:officina/A")).data.count(b'class="stock-item ') == 1
    locations.save(locations.fields("R02","Settore"),src["uid"])
    assert codes("lagerort:settore/r02") == ["P11"] and codes("emplacement:Officina") == []


def test_two_operators_review_same_rows_in_reverse_order(login):
    db.upsert_user("writer14", "Operator", "", "local", "demo", role="writer", warehouse_ids=[1])
    one = login()
    two = login("writer14", "demo")
    _, dst, ids = batches()
    rows = editor(*one, "transfer", "lot", list(map(str, ids[:2])))
    items = [dict(row, amount=1, serials=[s]) for row, s in zip(rows, ["A1", "B2"])]
    request = dict(action="transfer", items=items, destination=dst["uid"])
    first, _ = review(*one, request)
    other, _ = review(*two, dict(request, items=items[::-1]))
    assert apply(*two, first).status_code == 409
    ready = Barrier(2)

    def transfer(user, body):
        ready.wait(timeout=15)
        return apply(*user, body).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        a = pool.submit(transfer, one, first)
        b = pool.submit(transfer, two, other)
        assert sorted((a.result(timeout=30), b.result(timeout=30))) == [200, 409]
    assert [db.get_article_batch(bid)["quantity"] for bid in ids] == [4,2,7]
    assert sum(r["action"] == "batch_transfer" for r in db.list_audit_logs()) == 2


def test_stale_category_path_cancels_the_whole_selection(login):
    client, h = login()
    batches()
    category = db.ensure_category("Accessori")
    items = editor(client, h, "categories", "article", ["P11", "P22"])
    body = dict(action="categories", items=items, mode="replace", categories=[category])
    confirmed, _ = review(client, h, body)
    db.upsert_category("Utensili", category_id=category)
    assert apply(client, h, confirmed).status_code == 409
    assert all(category not in db.get_article_category_ids(key) for key in ("P11","P22"))
    for bad in ([], [True], [-1], [1.5], ["123"]):
        assert client.post("/api/bulk/review", headers=h, json=dict(body, categories=bad)).status_code == 400
    assert client.post("/bulk", headers=h, data=dict(kind="article", action="transfer",
                       selected=[], back="//outside.invalid")).location == "/articles"
