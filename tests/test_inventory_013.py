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
    data = {"part": parts, "stock": lots, "stock/location": [{"pk": 3, "pathstring": "Lab / Scaffale A"}],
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
            base_url="https://inventree.invalid/site", token="demo-value", scope="full", **options))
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
    db.upsert_user("reader", "Reader", "", "local", "sample", role="reader")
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
