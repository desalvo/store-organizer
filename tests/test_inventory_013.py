import json
import re
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

import pytest
import requests

from app import db
from app.catalog import Article
from scripts.check_vision import label


def inventory(login, monkeypatch):
    client, headers = login()
    parts = [{"pk": 42, "IPN": "IP-42", "name": "Scheda", "image": "/media/full.png",
              "category_detail": {"name": "Schede", "pathstring": "Computer / Schede"},
              "category_path": [{"name": "Computer"}, {"name": "Schede"}], "description": "Nuova",
              "parameters": [{"template_detail": {"name": "Potenza", "units": "W"}, "data": "12"}]},
             {"pk": 43, "IPN": "IP-43", "name": "Cavo", "default_location_detail": {"pathstring": "Officina"}}]
    lots = [{"pk": 51, "part": 42, "quantity": "3.000", "batch": "B-7", "serial": "S-125",
             "location": 3, "purchase_price": "1.25", "purchase_price_currency": "EUR"},
            {"pk": 54, "part": 42, "quantity": 4, "location_detail": {"pathstring": "Lab / C5"}},
            {"pk": 56, "part": 43, "quantity": 6, "in_stock": False}]
    data = {"company": [], "part": parts, "stock": lots, "stock/location": [{"pk": 3, "pathstring": "Lab / Scaffale A"}],
            "company/part/manufacturer": [{"pk": 1, "part": 42, "manufacturer_detail": {"name": "Acme"}, "MPN": "XR42"},
                                          {"pk": 2, "part": 42, "manufacturer_detail": {"name": "Contoso"}, "MPN": "Q3"}],
            "company/part": [{"pk": 3, "part": 42, "supplier_detail": {"name": "Rivenditore"}, "SKU": "ZZ32"}]}
    fetched = []

    def get(url, headers, allow_redirects, **options):
        dest = urlsplit(url)
        assert not allow_redirects and dest.hostname == "inventree.invalid"
        assert headers["Authorization"] == "Token demo-value"
        response = requests.Response()
        response.status_code = 200
        response._content_consumed = True
        if "/media/" in dest.path:
            fetched.append(dest.path)
            response._content = label(["Brand: NOVA"])
            if "invalid" in dest.path:
                response._content = b"<html>not an image</html>"
        else:
            assert dest.path.startswith("/site/api/")
            resource = dest.path[len("/site/api/"):-1]
            rows = data[resource]
            if rows is None:
                response.status_code = 403
            response._content = json.dumps(rows).encode()
        return response

    monkeypatch.setattr(requests, "get", get)

    def call(**options):
        response = client.post("/api/import/inventree", headers=headers, json=dict(
            base_url="https://inventree.invalid/site", token="demo-value", scope=options.pop("scope", "full"), **options))
        assert b"demo-value" not in response.data
        return response

    return client, call, data, fetched


def test_recover_inventory_from_012(login, monkeypatch, tmp_path):
    client, run, data, photos = inventory(login, monkeypatch)
    db.upsert_article(Article("IP42", "Titolo personalizzato", image_url="https://inventree.invalid/media/old.png"),
                      source="InvenTree")
    assert run().status_code == 409
    summary = run(preview=1).json
    assert (summary["units"], summary["batches"], summary["photos"]) == (7, 2, 1)
    assert not photos and not db.list_article_batches("IP42")
    result = run(revision=summary["revision"]).json
    assert result["copied"] == 1 and result["locations"] == 2 and result["imported"] == 2
    article = db.get_article("IP42")
    assert article["quantity"] == 7 and article["brand"] == "Acme" and article["description"] == "Nuova"
    assert article["name"] == "Titolo personalizzato"
    assert article["categories"][0]["path"] == "Computer / Schede"
    assert db.get_article("IP43")["quantity"] == 0
    assert article["image_url"].startswith("/uploads/article-images/")
    assert client.get(article["image_url"]).data.startswith(b"\xff\xd8")
    page = client.get("/articles/IP42").get_data(as_text=True)
    for text in ("XR42", "Contoso", "Rivenditore", "ZZ32", "Potenza", "Lab / Scaffale A", "B-7"):
        assert text in page
    assert len(db.list_articles("Scaffale A")) == len(db.list_articles("XR42")) == 1
    assert len(db.list_articles_by_brand("Contoso")) == 1
    assert len(db.list_articles_by_brand("Acme")) == 1
    assert "Titolo personalizzato" in client.get("/?producer=Contoso").get_data(as_text=True)
    assert "Titolo personalizzato" not in client.get("/?producer=Ac").get_data(as_text=True)
    batch = next(b for b in article["batches"] if b["batch_code"] == "B-7")
    assert batch["serial_numbers"] == "S-125" and batch["purchase_unit_price"] == "1.25"
    data["part"][0]["IPN"] = "X-999"
    again = run(preview=1).json
    assert again["units"] == 0 and again["protected"] == 1
    assert run(revision=again["revision"]).status_code == 200
    assert db.get_article("X999") is None
    assert db.get_article("IP42")["quantity"] == 7 and len(photos) == 1
    assert len(list((tmp_path / "uploads/article_images").glob("*.jpg"))) == 1
    for b in article["batches"]:
        db.delete_article_batch(b["id"])
    assert run(preview=1).json["units"] == 0


def test_preserve_local_and_recheck_stock(login, monkeypatch):
    _, run, data, photos = inventory(login, monkeypatch)
    revision = run(preview=1).json["revision"]
    data["stock"][0]["quantity"] = 20
    assert run(revision=revision).status_code == 409
    assert db.get_article("IP42") is None and not photos
    db.upsert_article(Article("IP42", "Local", image_url="/uploads/article-images/local.jpg"), quantity=1)
    info = run(preview=1).json
    assert info["preserved"] == 1 and not info["batches"]
    revision = run(preview=1, mode="update").json["revision"]
    db.update_article_quantity("IP42", 12)
    assert run(revision=revision, mode="update").status_code == 409
    revision = run(preview=1, mode="update").json["revision"]
    assert run(revision=revision, mode="update").json["protected"] == 1
    assert db.get_article("IP42")["quantity"] == 12 and not photos


def test_refuse_external_photos_and_fractional_stock(login, monkeypatch):
    _, run, data, photos = inventory(login, monkeypatch)
    data["stock"][1]["quantity"] = "0.625"
    data["part"][0]["image"] = "https://elsewhere.invalid/media/leak.png"
    data["part"][0]["thumbnail"] = "/media/invalid.png"
    data["company/part"] = None
    info = run(preview=1).json
    assert info["fractional"] == 1 and info["units"] == 0 and info["warnings"]
    result = run(revision=info["revision"]).json
    assert result["photo_failures"] == ["IP42"] and photos == ["/media/invalid.png"]
    item = db.get_article("IP42")
    assert item["quantity"] == 0 and not item["image_url"] and item["inventree"]["stock"][1]["quantity"] == "0.625"


def test_reject_incomplete_stock_and_roll_back_images(login, monkeypatch, tmp_path):
    _, run, data, _ = inventory(login, monkeypatch)
    data["stock"].append(data["stock"][0])
    assert run(preview=1).status_code == 400
    data["stock"].pop()
    preview = run(preview=1).json
    with patch.object(db, "create_article_batch", side_effect=ValueError("test rollback")):
        assert run(revision=preview["revision"]).status_code == 400
    assert not db.list_articles()
    assert not list(Path(tmp_path, "uploads/article_images").iterdir())


def test_nested_categories_and_stock_control(login):
    client, headers = login()
    root = db.upsert_category("Strumenti")
    child = db.upsert_category("Ottica", parent_id=root)
    db.upsert_article(Article("A11", "Lente"))
    db.assign_article_categories("A11", [root, child])
    db.upsert_article(Article("B22", "Cavo"))
    page = client.get(f"/?category={root}").get_data(as_text=True)
    assert page.count('class="stock-item ') == 1
    categories = json.loads(re.search('id="category-data">([^<]+)', page)[1])
    assert next(item["count"] for item in categories if item["id"] == str(root)) == 1

    def revision():
        html = client.get("/articles/A11").get_data(as_text=True)
        return re.search('name="revision" value="([^"]+)"', html)[1]

    def change(rev, **values):
        return client.post("/articles/A11/stock", headers=headers, data=dict(revision=rev, **values))

    init = revision()
    assert change(init, quantity=5).status_code == 302
    assert change(init, quantity=99).status_code == 302
    item = db.get_article("A11")
    assert item["quantity"] == 5
    first = item["batches"][0]["id"]
    second = db.create_article_batch("A11", 4, batch_code="C", location="Sala")["id"]
    confirm = {**headers, "X-Confirm-Delete": "A11"}
    assert client.delete("/api/articles/A11", headers=confirm).status_code == 409
    with pytest.raises(ValueError):
        db.delete_article("A11")
    assert change(revision(), **{f"batch_{first}": 1, f"batch_{second}": 8}).status_code == 302
    assert db.get_article("A11")["quantity"] == 9
    assert db.get_article_batch(second)["location"] == "Sala"
    assert change(revision(), **{f"batch_{first}": 0, f"batch_{second}": 0}).status_code == 302
    assert client.delete("/api/articles/A11", headers=headers).status_code == 409
    assert client.delete("/api/articles/A11", headers=confirm).status_code == 200
    assert db.get_article("A11") is None and db.get_article("B22")


def test_reader_can_browse_but_not_edit(login):
    db.upsert_user("reader", "Reader", "", "local", "sample", role="reader", warehouse_ids=[1])
    client, headers = login("reader", "sample")
    db.upsert_article(Article("C14", "Faro", brand="Alfa"))
    assert client.get("/operators/producers").status_code == 200
    assert b'data-stock-form' not in client.get("/articles/C14").data
    result = client.post("/articles/C14/stock", headers=headers, data={"quantity": 1})
    assert result.status_code == 302 and result.location == "/" and db.get_article("C14")["quantity"] == 0
    assert client.delete("/api/articles/C14", headers={**headers, "X-Confirm-Delete": "C14"}).status_code == 403


def test_blank_inventree_thumbnail_is_not_a_photo(login, monkeypatch):
    from app.inventree_import import _article_from_inventree_part
    _, run, data, photos = inventory(login, monkeypatch)
    blank = "https://inventree.invalid/site/static/img/blank_image.thumbnail.png?version=1"
    data["part"][1].update(thumbnail=blank, image=None)
    db.upsert_article(Article("IP43", "Cavo",image_url=blank),source="InvenTree")
    assert not _article_from_inventree_part(data["part"][1]).image_url
    preview = run(preview=1).json
    assert preview["photos"]==1
    saved = run(revision=preview["revision"]).json
    assert saved["copied"]==1 and not saved["photo_failures"] and len(photos)==1
    assert db.get_article("IP43")["image_url"]==""
    assert run(preview=1).json["photos"]==0
    data["part"][1]["thumbnail"]="/media/invalid.png"
    preview = run(preview=1).json
    assert preview["photos"]==1
    assert run(revision=preview["revision"]).json["photo_failures"]==["IP43"]


def test_product_code_repairs_hash_and_description_atomically(login, monkeypatch):
    client, run, data, photos = inventory(login, monkeypatch)
    part = data["part"][0]
    old = "ab43" * 16
    part.pop("image")
    part.update(IPN="", barcode_hash=old, ean="8001234567893", description="Nuova descrizione")
    data["company/part/manufacturer"][0]["MPN"] = "XR-42.7"
    url = "https://inventree.invalid/site/media/part_images/old.png"
    db.upsert_article(Article(old, "Locale", description="![Foto](" + url + ")"), source="InvenTree")
    category = db.upsert_category("Locale")
    db.assign_article_categories(old, [category])
    lot = db.create_article_batch(old, 3, batch_code="LAB")
    doc = db.add_batch_document(lot["id"], "doc.pdf", "doc.pdf", "application/pdf", 1)
    info = run(preview=1).json
    assert info["renamed"] == info["protected"] == info["photos"] == 1
    assert info["sample"][0]["code"] == "XR-42.7" and not photos
    assert db.get_article(old) and not db.get_article("XR427")
    result = run(revision=info["revision"]).json
    assert result["copied"] == 1 and len(photos) == 1
    item = db.get_article("XR427")
    assert item["description"] == "Nuova descrizione" and item["product_code"] == "XR-42.7"
    assert item["name"] == "Locale" and item["quantity"] == 3 and category in item["category_ids"]
    assert item["batches"][0]["id"] == lot["id"]
    assert db.get_batch_document(doc["id"])["article_barcode"] == "XR427"
    assert not db.get_article(old)
    assert db.fetchone("SELECT count(*) AS n FROM inventory_history WHERE barcode=:old", {"old": old})["n"] == 0
    assert client.get(item["image_url"]).data.startswith(b"\xff\xd8")
    page = client.get("/articles/" + old).get_data(as_text=True)
    assert "XR-42.7" in page and old not in page and url not in page
    assert "XR-42.7" in client.get("/statistics?barcode=XR-42.7").get_data(as_text=True)
    assert client.get("/api/articles/8001234567893").json["article"]["barcode"] == "XR427"
    repeat = run(preview=1).json
    assert repeat["renamed"] == repeat["units"] == repeat["photos"] == 0
    assert run(revision=repeat["revision"]).json["created"] == 0
    assert db.get_article("XR427")["quantity"] == 3


def test_product_code_collision_does_not_merge(login, monkeypatch):
    client, run, data, photos = inventory(login, monkeypatch)
    data["part"][0].update(barcode_hash="originalhash", IPN="")
    db.upsert_article(Article("originalhash", "A"), source="InvenTree")
    db.upsert_article(Article("XR42", "B"))
    assert run(preview=1).status_code == 400
    assert not photos and db.get_article("originalhash")["name"] == "A" and db.get_article("XR42")["name"] == "B"


def test_identifiers_and_photo_link_only(login, monkeypatch):
    client, run, data, photos = inventory(login, monkeypatch)
    data["company/part/manufacturer"].clear()
    part, other = data["part"]
    part.update(IPN="", barcode_hash="hash1", image="", description="Note\n/media/sample.png")
    other.update(IPN="", barcode_hash="hash2", image="https://elsewhere.invalid/media/other.png")
    info = run(preview=1).json
    assert info["fallback"] == 1
    result = run(revision=info["revision"]).json
    assert photos == ["/media/sample.png"] and result["copied"] == 1
    assert db.get_article("ZZ32")["description"] == "Note"
    assert db.get_article("INV43")["product_code"] == "INV-43"
    other.update(IPN="P-43", ean="8001234567893")
    info = run(preview=1).json
    assert info["renamed"] == 1
    assert run(revision=info["revision"]).json["created"] == 0
    assert db.get_article("P43")["product_code"] == "P-43" and not db.get_article("INV43")


def test_catalogue_keeps_known_mpn_and_preserves_link_on_failure(login, monkeypatch):
    client, run, data, photos = inventory(login, monkeypatch)
    part = data["part"][0]
    part.update(IPN="", image="", barcode="a4" * 24, description="Dettagli\nmedia/invalid.png")
    result = run(revision=run(preview=1).json["revision"]).json
    assert result["photo_failures"] == ["XR42"]
    assert db.get_article("XR42")["description"] == part["description"]
    assert db.resolve_article_code(part["barcode"]) == "XR42"
    part.update(ean="8001234567893", description='Dettagli <img src="/media/board.png">')
    preview = run(scope="catalog", mode="update", preview=1).json
    assert preview["sample"][0]["code"] == "XR42"
    assert run(scope="catalog", mode="update", revision=preview["revision"]).json["copied"] == 1
    assert db.get_article("XR42")["description"] == "Dettagli"
    assert db.get_article("XR42")["product_code"] == "XR42"


def test_full_directories_and_protected_reimport(login,monkeypatch):
    from app import locations, profiles
    client,run,data,photos = inventory(login,monkeypatch)
    data["company"] = [dict(pk=20,name="Acme",website="https://acme.invalid",image="/media/logo.png",
                            phone="123",contact="Test",link="https://acme.invalid/contact",is_manufacturer=True,
                            primary_address={"line1":"Via Roma","country":"IT"}),
                       dict(pk=22,name="Solo",is_manufacturer=True,website="javascript:bad"),
                       dict(pk=23,name="Non produttore",is_supplier=True)]
    data["stock/location"].extend([dict(pk=11,name="Lab"),dict(pk=12,name="Vuoto",parent=11,description="Ingresso")])
    plan = run(preview=1).json
    assert plan["producer_count"]==3 and plan["logos"]==1 and plan["location_count"]==5
    assert not photos and not locations.listing()
    data["company"][0]["phone"]="999"
    assert run(revision=plan["revision"]).status_code==409
    result = run(revision=run(preview=1).json["revision"]).json
    assert result["logos_copied"]==1 and result["copied"]==1 and not result["logo_failures"]
    brand = db.get_brand_summary("Acme")
    assert brand["profile"]["address"]=="Via Roma, IT" and brand["profile"]["phone"]=="999"
    assert brand["image_url"]==db.get_article("IP42")["brand_image_url"]
    assert client.get(brand["image_url"]).data.startswith(b"\xff\xd8")
    assert db.get_brand("Solo")["website_url"]=="" and db.get_brand("Non produttore") is None
    assert db.get_brand_summary("Contoso")["image_url"]==""
    assert any(p["label"]=="Lab / Vuoto" and p["notes"]=="Ingresso" for p in locations.listing())
    uid = next(l["location_id"] for l in db.list_article_batches("IP42") if l["batch_code"]=="B-7")
    locations.save(locations.fields("Rinominata",notes="Locale"),uid)
    profiles.save("Acme",db.get_brand("Acme"),{"phone":"Locale"})
    second = run(preview=1).json
    assert second["units"]==second["logos"]==0
    assert run(revision=second["revision"]).status_code==200
    assert db.get_brand_summary("Acme")["profile"]["phone"]=="Locale" and len(photos)==2
    assert locations.get(uid)["label"]=="Rinominata" and len(locations.listing())==5


def test_directories_without_parts_or_downloads(login,monkeypatch):
    from app import locations
    client,run,data,photos = inventory(login,monkeypatch)
    for k in ("part","company/part","company/part/manufacturer","stock"):
        data[k] = []
    data["company"] = [dict(pk=7,name="Alfa",image="https://other.invalid/img",is_manufacturer=True)]
    plan = run(preview=1,stock=0).json
    assert not plan["sample"] and plan["producer_count"]==plan["location_count"]==1
    result = run(stock=0,revision=plan["revision"]).json
    assert result["logo_failures"]==["Alfa"] and not photos and len(locations.listing())==1
    assert db.get_brand("Alfa")
