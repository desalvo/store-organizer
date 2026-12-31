"""Integration check for the empty, loopback-only InvenTree service started by CI."""
import os
import re
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory

import requests

from app import create_app, db
from app.catalog import Article
from scripts.check_vision import label


def check():
    # The only writable source here is the disposable service allocated by this job.
    base = "http://127.0.0.1:18080"
    session = requests.Session()
    session.trust_env = False
    response = session.get(base + "/api/user/token/", params={"name": "store-ci"},
                           auth=("store_ci", os.environ["INVENTREE_ADMIN_PASSWORD"]), timeout=15)
    response.raise_for_status()
    token = response.json()["token"]
    session.headers.update(Authorization="Token " + token)

    def api(method, path, **fields):
        res = session.request(method, base + "/api/" + path[1:] if path.startswith("/") else base + "/api/part/" + path, json=fields or None,
                              allow_redirects=False, timeout=15)
        if res.status_code not in (200, 201):
            raise RuntimeError(f"InvenTree {method} {path}: {res.status_code} {res.text[:250]}")
        return res.json()

    assert api("GET", "") in ([], {"count": 0, "next": None, "previous": None, "results": []})
    cat = api("POST", "category/", name="Rete", description="Componenti di rete")
    created = []
    for number in range(1, 102):
        part = api("POST", "", name=f"Switch {number}", IPN=f"SO-0{number}",
            category=cat["pk"], description="Catalogo laboratorio")
        created.append(part["pk"])

    with TemporaryDirectory() as work:
        for variable in ("SO_DATABASE_URL", "SO_POSTGRES_URL"):
            os.environ.pop(variable, None)
        password = secrets.token_hex(24)
        os.environ.update(SO_DATABASE_BACKEND="sqlite", SO_UPLOAD_DIR=work + "/uploads", SO_DB_PATH=str(Path(work) / "store.db"),
                          ADMIN_USERNAME="admin", ADMIN_INITIAL_PASSWORD=password,
                          SECRET_KEY=secrets.token_hex(32))
        app = create_app()
        app.testing = True
        db.upsert_article(Article("SO01", "Scheda locale", brand="Lab"), quantity=12)
        client = app.test_client()
        html = client.get("/login").get_data(as_text=True)
        csrf = re.search('name="csrf_token" value="([^"]+)"', html)[1]
        assert client.post("/login", data=dict(username="admin", password=password, csrf_token=csrf)).status_code == 302
        html = client.get("/").get_data(as_text=True)
        csrf = re.search('name="csrf-token" content="([^"]+)"', html)[1]

        def run(**options):
            result = client.post("/api/import/inventree", headers={"X-CSRFToken": csrf},
                                 json=dict(base_url=base, token=token, **options))
            assert result.status_code == 200, result.json.get("error")
            assert token not in result.get_data(as_text=True)
            return result.json

        plan = run(preview=1, mode="new")
        assert plan["created"] == 100 and plan["preserved"] == 1 and plan["pages"] == 2
        assert db.get_article("SO02") is None
        assert run(revision=plan["revision"], mode="new")["imported"] == 100
        assert db.get_article("SO01")["name"] == "Scheda locale"
        plan = run(preview=1)
        assert plan["updated"] == 101 and plan["created"] == 0
        assert run(revision=plan["revision"])["imported"] == 101
        first = db.get_article("SO01")
        assert first["quantity"] == 12 and first["brand"] == "Lab" and first["name"] == "Switch 1"
        assert db.get_article("SO02")["category"] == "Rete"
        assert len(db.list_articles()) == 101 and db.get_article("SO03")["quantity"] == 0
        # Recover a legacy import in place, using the real related-resource APIs.
        target = created[1]
        maker = api("POST", "/company/", name="Part Lab", description="Test company",
                    is_supplier=True, is_manufacturer=True, website="https://example.org/")
        extra = api("POST", "", name="Module", category=cat["pk"], description="Board without IPN")
        api("POST", "/company/part/manufacturer/", part=extra["pk"], manufacturer=maker["pk"], MPN="XR-99.A")
        mp = api("POST", "/company/part/manufacturer/", part=target, manufacturer=maker["pk"], MPN="XR-42")
        api("POST", "/company/part/", part=target, supplier=maker["pk"], manufacturer_part=mp["pk"], SKU="Q-554")
        room = api("POST", "/stock/location/", name="Deposito", description="Stock room")
        shelf = api("POST", "/stock/location/", name="Scaffale", description="Shelf", parent=room["pk"])
        api("POST", "/stock/", part=target, location=shelf["pk"], quantity=7, batch="CI-11")
        api("POST", "/stock/", part=target, location=room["pk"], quantity=5, batch="CI-12")
        api("POST", "/stock/", part=created[0], location=room["pk"], quantity=40)
        api("POST", "/stock/location/", name="Riserva", description="Empty")
        logo = session.patch(base + f"/api/company/{maker['pk']}/", timeout=20,
                             files={"image": ("logo.png", label(["Brand: Part Lab"]), "image/png")})
        assert logo.status_code == 200 and logo.json()["image"]
        img = session.patch(base + f"/api/part/{target}/", timeout=20,
                            files={"image": ("sample.png", label(["Brand: Part Lab"]), "image/png")})
        assert img.status_code == 200 and img.json()["image"]
        info = run(scope="full", mode="fill", preview=1)
        assert not info["warnings"], info["warnings"]
        assert info["photos"] == 1, info["photos"]
        assert info["units"] == 12 and info["protected"] == 1 and info["batches"] == 2, info["units"]
        saved = run(scope="full", mode="fill", revision=info["revision"])
        assert saved["copied"] == 1 and not saved["photo_failures"], (saved["copied"], saved["photo_failures"][:3])
        item = db.get_article("SO02")
        producer = db.get_brand_summary("Part Lab")
        assert producer["website_url"].startswith("https://example.org")
        assert producer["image_url"].startswith("/uploads/producer-logos/")
        assert client.get(producer["image_url"]).data.startswith(b"\xff\xd8")
        assert saved["logos_copied"] == 1 and saved["location_count"] == 3
        assert all(b["location_id"] for b in item["batches"])
        assert item["brand"] == "Part Lab" and item["image_url"].startswith("/uploads/article-images/")
        assert client.get(item["image_url"]).data.startswith(b"\xff\xd8")
        assert item["quantity"] == 12 and db.get_article("SO01")["quantity"] == 12
        assert {b["batch_code"] for b in item["batches"]} == {"CI-11", "CI-12"}
        assert any("Scaffale" in b["location"] and "Deposito" in b["location"] for b in item["batches"])
        assert item["inventree"]["manufacturers"][0]["code"] == "XR-42"
        assert item["inventree"]["suppliers"][0]["code"] == "Q-554"
        repeat = run(scope="full", mode="fill", preview=1)
        assert repeat["logos"] == 0
        assert repeat["units"] == 0 and repeat["photos"] == 0 and repeat["protected"] == 2
        run(scope="full", mode="fill", revision=repeat["revision"])
        assert len(db.get_article("SO02")["batches"]) == 2 and len(db.list_articles()) == 102
        assert db.get_article("XR99A")["product_code"] == "XR-99.A"
        print("InvenTree no IPN, related MPN preserved OK")
        print("Full inventory OK: real image, manufacturer, MPN, supplier, SKU, nested locations, two lots, 12 units")
        print("InvenTree OK: 102 real parts over 2 pages, preview, insert only, reimport, categories and local stock")


if __name__ == "__main__":
    check()
