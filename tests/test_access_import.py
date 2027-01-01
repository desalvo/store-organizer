import io
import secrets
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
import requests
from sqlalchemy.exc import OperationalError

from app import auth, create_app, db, routes
from app.catalog import Article
from app.external_services import LookupResult


@pytest.mark.parametrize("key, value", [
    ("SO_DISABLE_CSRF", "1"), ("SO_SESSION_COOKIE_SECURE", "0"),
    ("SECRET_KEY", "replace-with-at-least-32-random-characters"),
    ("ADMIN_INITIAL_PASSWORD", "replace-with-a-long-random-password"),
])
def test_unsafe_production_rejected_before_bootstrap(key, value, monkeypatch, tmp_path):
    monkeypatch.setenv("SO_PRODUCTION", "1")
    monkeypatch.setenv("SECRET_KEY", secrets.token_hex(32))
    monkeypatch.setenv("ADMIN_INITIAL_PASSWORD", secrets.token_hex(16))
    monkeypatch.setenv(key, value)
    with pytest.raises(RuntimeError):
        create_app()
    assert not (tmp_path / "store.sqlite3").exists()


def test_production_session_and_probes(monkeypatch):
    monkeypatch.setenv("SO_PRODUCTION", "1")
    monkeypatch.setenv("SECRET_KEY", secrets.token_hex(32))
    monkeypatch.setenv("ADMIN_INITIAL_PASSWORD", secrets.token_hex(16))
    client = create_app().test_client()
    page = client.get("/login", base_url="https://localhost")
    assert page.cache_control.no_store
    assert "Secure" in page.headers["Set-Cookie"]
    assert page.headers["Strict-Transport-Security"]
    assert client.get("/ready").status_code == 200
    monkeypatch.setattr(routes, "fetchone", MagicMock(side_effect=OperationalError(None, None, Exception())))
    assert client.get("/ready").status_code == 503
    assert client.get("/health").status_code == 200


def test_permissions_and_disabled_session(login):
    db.upsert_user("reader", "Reader", "", "local", "sample", warehouse_ids=[1])
    client, headers = login("reader", "sample")
    assert client.get("/admin/backup").status_code == 302
    assert client.post("/api/articles/manual", headers=headers, json={}).status_code == 403
    assert client.post("/api/import/inventree", headers=headers, json={}).status_code == 403
    assert client.get("/api/articles").status_code == 200
    db.upsert_user("reader", "Reader", "", "local", is_active=False)
    assert client.get("/api/articles").status_code == 302
    assert auth.authenticate_local("reader", "sample") is None


def test_logout_and_local_login_configuration(login):
    client, headers = login()
    assert client.get("/logout").status_code == 405
    assert client.post("/logout").status_code == 400
    assert client.post("/logout", headers=headers).status_code == 302
    assert client.get("/admin").status_code == 302
    db.set_config("auth.local.enabled", "0")
    assert auth.authenticate_local("admin", "admin") is None


def test_external_identity_binding_and_disabled_user(app):
    assert auth._external_user("admin", "User", "", "ldap", "cn=admin") is None
    assert auth._external_user("admin", "User", "", "sso", "user1") is None
    assert auth._external_user("u", "User", "", "sso", "user1").role == "reader"
    assert auth._external_user("u", "User", "", "sso", "user2") is None
    assert auth._external_user("u", "User", "", "ldap", "user1") is None
    db.upsert_user("u", "", "", "sso", external_id="user1", is_active=False)
    assert auth._external_user("u", "", "", "sso", "user1") is None


def test_ldap_directory_and_sso_callback(app, monkeypatch):
    db.set_config("auth.ldap.enabled", "1")
    db.set_config("auth.ldap.server_uri", "ldaps://directory.invalid")
    db.set_config("auth.ldap.user_base_dn", "dc=example")
    entry = SimpleNamespace(entry_dn="uid=operator,dc=example", cn="Operator", mail="")
    directory = MagicMock()
    directory.return_value.__enter__.return_value.entries = [entry]
    monkeypatch.setattr(auth, "Connection", directory)
    assert auth.authenticate_ldap("operator", "") is None
    assert auth.authenticate_ldap("operator", "example").auth_type == "ldap"
    assert directory.call_count == 2
    assert auth.handle_sso_callback() is None
    db.set_config("auth.sso.enabled", "1")
    db.set_config("auth.sso.client_id", "test")
    db.set_config("auth.sso.client_secret", secrets.token_hex(16))
    oauth = MagicMock()
    monkeypatch.setattr(auth, "oauth", oauth)
    oauth.register.return_value = oauth.store_sso
    oauth.store_sso.authorize_access_token.return_value = {"userinfo": {"sub": "u1", "preferred_username": "person"}}
    assert auth.handle_sso_callback().role == "reader"
    oauth.store_sso.authorize_access_token.return_value = {"userinfo": {"sub": "u2", "preferred_username": "person"}}
    assert auth.handle_sso_callback() is None


@pytest.mark.parametrize("page,key", [("auth", "auth.ldap.bind_password"), ("providers", "provider.barcodelookup.api_key")])
def test_secrets_not_echoed_and_clear_is_explicit(page, key, login):
    client, headers = login()
    value = secrets.token_hex(17)
    db.set_config(key, value)
    path = "/admin/" + page
    assert value not in client.get(path).get_data(as_text=True)
    assert client.post(path, headers=headers, data={key: ""}).status_code == 302
    assert db.get_config(key) == value
    client.post(path, headers=headers, data={"clear." + key: "1"})
    assert db.get_config(key) == ""


def test_external_lookup_preview_and_csrf_persistence(login, monkeypatch):
    client, headers = login()
    code = "8000500310427"
    result = LookupResult(True, "fixture", article=Article(code, "Caffè"))
    monkeypatch.setattr(routes.plugin_manager, "lookup", lambda text: ({"value": code}, [result]))
    path = "/api/articles/" + code
    assert client.get(path).json["persisted"] is False
    assert db.get_article(code) is None
    assert client.post(path).status_code == 400
    assert client.post(path, headers=headers).json["persisted"] is True
    assert db.get_article(code)["name"] == "Caffè"


def test_writer_csv_and_paginated_inventree(login, monkeypatch):
    db.upsert_user("op", "Writer", "", "local", "sample", role="writer", warehouse_ids=[1])
    writer, headers = login("op", "sample")
    payload = {"file": (io.BytesIO(b"\xef\xbb\xbfbarcode,name\n0123,Switch\n"), "list.csv")}
    assert writer.post("/api/import/csv", data=payload, headers=headers).json["imported"] == 1
    assert db.get_article("0123")["name"] == "Switch"
    assert writer.post("/api/import/inventree", headers=headers).status_code == 403
    client, headers = login()
    pages = [
        {"results": [{"IPN": "A1", "name": "First"}], "next": "?page=2"},
        {"results": [{"metadata": {"ean": "002"}, "name": "Second"}]},
    ]
    def page(url, **kwargs):
        data = pages.pop(0)
        return SimpleNamespace(status_code=200, json=lambda: data, raise_for_status=lambda: None)
    monkeypatch.setattr(requests, "get", page)
    response = client.post("/api/import/inventree", headers=headers,
                           json={"base_url": "https://inventree.invalid", "token": "test"})
    assert response.json["imported"] == 2 and db.get_article("002")["name"] == "Second"


@pytest.mark.parametrize("next_page", ["https://other.invalid/api/part/", "/api/part/?limit=100", "/other/"])
def test_import_rejects_bad_pagination_before_persisting(login, monkeypatch, next_page):
    client, headers = login()
    data = {"results": [{"IPN": "A1"}], "next": next_page}
    get = MagicMock(return_value=SimpleNamespace(status_code=200, json=lambda: data, raise_for_status=lambda: None))
    monkeypatch.setattr(requests, "get", get)
    response = client.post("/api/import/inventree", headers=headers,
                           json={"base_url": "https://inventree.invalid", "token": "test"})
    assert response.status_code == 400 and get.call_count == 1
    assert db.get_article("A1") is None


def test_inventree_preview_requires_same_plan_and_preserves_stock(login, monkeypatch):
    client, headers = login()
    db.upsert_article(Article("P44", "Old"), quantity=5)
    parts = [{"IPN": "P-44", "name": "New", "barcode_hash": "ignore"},
             {"metadata": {"ean": "0012"}, "name": "Spare"}, {"name": "Without code"}]
    mock = SimpleNamespace(status_code=200, json=lambda: parts, raise_for_status=lambda: None)
    monkeypatch.setattr(requests, "get", MagicMock(return_value=mock))
    path = "/api/import/inventree"
    form = {"base_url": "https://inventree.invalid", "token": "test"}
    result = client.post(path, headers=headers, data=dict(form, preview="1")).json
    assert (result["created"], result["updated"], result["skipped"]) == (1, 1, 1)
    assert db.get_article("P44")["name"] == "Old" and db.get_article("0012") is None
    parts[0]["name"] = "Changed"
    form["revision"] = result["revision"]
    assert client.post(path, headers=headers, data=form).status_code == 409
    assert db.get_article("P44")["name"] == "Old"
    parts[0]["name"] = "New"
    assert client.post(path, headers=headers, data=form).json["imported"] == 2
    assert db.get_article("P44")["quantity"] == 5 and db.get_article("P44")["name"] == "New"
    assert db.get_article("0012")["quantity"] == 0
    parts.append({"IPN": "P44"})
    assert client.post(path, headers=headers, data=form).status_code == 400


def test_both_manuals_cover_review_and_inventree(login):
    client, _ = login()
    for slug in ("user_guide", "admin_guide"):
        page = client.get("/docs/" + slug).get_data(as_text=True)
        for phrase in ("Access Tokens", "Mostra anteprima", "Conferma importazione", "Leggi foto"):
            assert phrase in page
        pdf = client.get("/docs/" + slug + ".pdf")
        assert pdf.status_code == 200 and pdf.data.startswith(b"%PDF")


def test_import_mode_local_changes_and_partial_metadata(login, monkeypatch):
    client, headers = login()
    db.upsert_article(Article("P44", "Originale", brand="Local", price="3.01", currency="CHF",
                              description="Note", image_url="/uploads/article-images/local.jpg"), quantity=8)
    parts = [{"IPN": "P-44", "name": "New", "thumbnail": "/media/thumb.png"},
             {"IPN": "P45", "name": "Cable", "category_detail": {"name": "Rete"}, "image": "/media/a.png"}]
    mock = SimpleNamespace(status_code=200, json=lambda: parts, raise_for_status=lambda: None)

    def get(url, **options):
        if "/media/" not in url:
            return mock
        from scripts.check_vision import label
        response = requests.Response()
        response.status_code = 200
        response._content = label(["P45"])
        response._content_consumed = True
        return response

    monkeypatch.setattr(requests, "get", get)


    def run(**options):
        return client.post("/api/import/inventree", headers=headers,
                           json=dict(base_url="https://inventree.invalid", token="test", **options))

    preview = run(mode="new", preview=1).json
    assert (preview["preserved"], preview["created"], preview["updated"]) == (1, 1, 0)
    assert run(mode="update", revision=preview["revision"]).status_code == 409
    assert run(mode="new", revision=preview["revision"]).json["imported"] == 1
    assert db.get_article("P44")["name"] == "Originale"
    photo = db.get_article("P45")["image_url"]
    assert photo.startswith("/uploads/article-images/")
    assert client.get(photo).data.startswith(b"\xff\xd8")
    assert db.get_article("P45")["category"] == "Rete"
    revision = run(preview=1).json["revision"]
    db.update_article_details("P44", "Locale", "Nuove note", "/uploads/article-images/local.jpg")
    assert run(revision=revision).status_code == 409
    assert db.get_article("P44")["name"] == "Locale"
    assert run(revision=run(preview=1).json["revision"]).json["imported"] == 2
    article = db.get_article("P44")
    assert (article["name"], article["brand"], article["quantity"], article["description"]) == (
        "New", "Local", 8, "Nuove note")
    assert article["image_url"] == "/uploads/article-images/local.jpg"
    assert article["price"] == "3.01" and article["currency"] == "CHF"


@pytest.mark.parametrize("count", [0, 2, "x"])
def test_incomplete_inventree_page_rolls_back(login, monkeypatch, count):
    client, headers = login()
    page = {"count": count, "results": [{"IPN": "A1", "name": "First"}]}
    mock = SimpleNamespace(status_code=200, json=lambda: page, raise_for_status=lambda: None)
    monkeypatch.setattr(requests, "get", MagicMock(return_value=mock))
    response = client.post("/api/import/inventree", headers=headers,
                           json={"base_url": "https://inventree.invalid", "token": "test"})
    assert response.status_code == 400
    assert db.get_article("A1") is None


def test_manual_toc_and_highlight(login):
    from app.routes import _markdown_to_html
    client, _ = login()
    for slug in ("user_guide", "admin_guide", "agid_production_guide"):
        page = client.get("/docs/" + slug + "?q=cap").get_data(as_text=True)
        assert 'href="#cap-01"' in page and 'id="cap-01"' in page
        assert '0.1.' in page
    page = _markdown_to_html('## 01 · Titolo\n\n- **Titolo**\n```\n<x>\n```', 'titolo')
    assert '<strong><mark>Titolo</mark></strong>' in page
    assert '&lt;x&gt;' in page and '<x>' not in page
