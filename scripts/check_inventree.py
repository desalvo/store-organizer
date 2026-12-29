"""Integration check for the empty, loopback-only InvenTree service started by CI."""
import os
import re
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory

import requests

from app import create_app, db
from app.catalog import Article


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
        res = session.request(method, base + "/api/part/" + path, json=fields or None,
                              allow_redirects=False, timeout=15)
        if res.status_code not in (200, 201):
            raise RuntimeError(f"InvenTree {method} {path}: {res.status_code} {res.text[:250]}")
        return res.json()

    assert api("GET", "") in ([], {"count": 0, "next": None, "previous": None, "results": []})
    cat = api("POST", "category/", name="Rete", description="Componenti di rete")
    for number in range(1, 102):
        api("POST", "", name=f"Switch {number}", IPN=f"SO-0{number}",
            category=cat["pk"], description="Catalogo laboratorio")

    with TemporaryDirectory() as work:
        for variable in ("SO_DATABASE_URL", "SO_POSTGRES_URL"):
            os.environ.pop(variable, None)
        password = secrets.token_hex(24)
        os.environ.update(SO_DATABASE_BACKEND="sqlite", SO_DB_PATH=str(Path(work) / "store.db"),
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
        print("InvenTree OK: 101 real parts over 2 pages, preview, insert only, reimport, categories and local stock")


if __name__ == "__main__":
    check()
