"""Inventory views share the same data, filters and permissions."""
import re

from app import db
from app.catalog import Article


def catalog(client, **params):
    response = client.get("/articles", query_string=params)
    assert response.status_code == 200
    return response.get_data(as_text=True)


def test_unique_cards_and_filters(login):
    client, _ = login()
    db.upsert_article(Article(barcode="C101", name="Cuscinetto", category="Meccanica"), quantity=5)
    db.upsert_article(Article(barcode="R201", name="Ricambio", category="Meccanica"), quantity=3)
    extra = db.upsert_category("Scorte")
    db.assign_article_categories("C101", db.get_article_category_ids("C101") + [extra])
    assert catalog(client).count('class="stock-item ') == 2
    selected = catalog(client, category=extra, view="list")
    assert 'class="stock-list"' in selected and 'data-open="stock-1"' in selected
    assert "Cuscinetto" in selected and "Ricambio" not in selected
    assert 'id="inventory-list" class="stock-grid"' in catalog(client, view="untrusted")
    assert "Nessun articolo trovato" in catalog(client, category=extra, min_qty=5)
    assert "Nessun articolo trovato" in catalog(client, category=extra, q="Ricambio")
    assert "Cuscinetto" in catalog(client, q="C101", min_qty=4)


def test_catalog_is_paged_independently_of_batch_management(login):
    client, _ = login()
    for i in range(25):
        db.upsert_article(Article(barcode=f"S{i:02d}", name=f"Scheda {i:02d}", category="Test"))
    assert catalog(client, article_page_size=2).count('class="stock-item ') == 24
    last = catalog(client, page=2, view="list", q="Scheda")
    assert last.count('class="stock-item ') == 1 and "Scheda 24" in last
    assert 'aria-label="Elenco"' in last


def test_scan_permissions_and_explicit_consent(login, monkeypatch):
    client, _ = login()
    monkeypatch.delenv("SO_LABEL_VISION_URL", raising=False)
    assert 'id="use-vision"' not in catalog(client)
    monkeypatch.setenv("SO_LABEL_VISION_URL", "http://store-organizer-vision:8080/v1/chat/completions")
    monkeypatch.setenv("SO_LABEL_VISION_MODEL", "Qwen3VL-2B")
    page = catalog(client)
    assert 'data-open="scan"' in page and 'capture="environment"' in page
    assert "checked" not in re.search(r'<input id="use-vision"[^>]*>', page)[0]
    db.upsert_user("reader", "Reader", "", "local", "sample", warehouse_ids=[1])
    reader, _ = login("reader", "sample")
    page = catalog(reader)
    for token in ('data-open="scan"', 'id="photo-form"', 'data-open="administration"', 'id="use-vision"'):
        assert token not in page
