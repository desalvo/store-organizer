from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import asdict, dataclass, replace
from io import StringIO
from urllib.parse import urljoin, urlsplit

import requests

from .catalog import Article, normalize_barcode


@dataclass
class ImportPlan:
    articles: list[Article]
    skipped: int
    pages: int

    def prepare(self, existing, mode, base_url):
        """Bind confirmation to the remote records and the affected local metadata."""
        changes, sample, revision = [], [], []
        created = updated = preserved = 0
        for article in self.articles:
            current = existing.get(article.barcode)
            revision.append((asdict(article), current))
            if current is None:
                created += 1
            elif mode == "new":
                preserved += 1
                continue
            else:
                updated += 1
                # A missing property is not an instruction to erase local data.
                keep = {key: current[key] for key in ("brand", "category", "description", "image_url",
                                                      "brand_image_url", "price")
                        if not getattr(article, key) and current[key]}
                if not article.price:
                    keep["currency"] = current["currency"] or article.currency
                if current["image_url"] and current["image_url"].startswith("/uploads/"):
                    keep["image_url"] = current["image_url"]
                if not article.name:
                    keep["name"] = current["name"]
                article = replace(article, **keep)
            if not article.name:
                article = replace(article, name="InvenTree Part")
            changes.append(article)
            if len(sample) < 10:
                sample.append(dict(code=article.barcode, name=article.name, update=current is not None,
                                   previous=current["name"] if current else ""))
        digest = hashlib.sha256(json.dumps(
            [base_url.rstrip("/"), mode, self.skipped, revision], sort_keys=True
        ).encode()).hexdigest()
        return changes, dict(created=created, updated=updated, skipped=self.skipped, preserved=preserved,
                             pages=self.pages, revision=digest, sample=sample)


def import_from_inventree_api(base_url: str, token: str, timeout: float = 15, *, plan=False):
    """Import Part records from an InvenTree server via REST API.

    The function reads /api/part/ and maps common InvenTree fields to Store
    Organizer fields. Barcode data may be in barcode_hash, IPN, MPN, SKU or
    custom metadata, depending on the InvenTree setup.
    """
    base = base_url.rstrip("/")
    origin = urlsplit(base)
    if origin.scheme not in {"https", "http"} or not origin.hostname or origin.username or origin.query or origin.fragment:
        raise ValueError("URL InvenTree non valido.")
    seen = set()
    codes = set()
    skipped = 0
    headers = {"Authorization": f"Token {token}", "Accept": "application/json"}
    url = f"{base}/api/part/?limit=100"
    expected_count = None
    received = 0
    articles: list[Article] = []
    while url:
        page = urlsplit(url)
        if (page.scheme, page.netloc) != (origin.scheme, origin.netloc):
            raise ValueError("Paginazione InvenTree fuori dal server configurato.")
        if page.path != origin.path + "/api/part/" or page.fragment:
            raise ValueError("Percorso di paginazione InvenTree non valido.")
        if url in seen or len(seen) >= 1000:
            raise ValueError("Paginazione InvenTree ciclica o oltre 1000 pagine.")
        seen.add(url)
        response = requests.get(url, headers=headers, timeout=timeout, allow_redirects=False)
        if 300 <= response.status_code < 400:
            raise ValueError("Usare l’URL diretto di InvenTree senza reindirizzamenti.")
        if response.status_code in (401, 403):
            raise ValueError("Accesso InvenTree negato. Verifica token e permessi di lettura delle parti.")
        if response.status_code == 404:
            raise ValueError("Endpoint non trovato. Usa l’URL base di InvenTree, senza /api/part/.")
        response.raise_for_status()
        try:
            data = response.json()
        except ValueError as exc:
            raise ValueError("Il server InvenTree non ha restituito JSON valido.") from exc
        if isinstance(data, list):
            rows = data
            url = ""
        elif isinstance(data, dict) and isinstance(data.get("results"), list):
            rows = data["results"]
            count = data.get("count")
            if count is not None:
                if type(count) is not int or count < 0 or (expected_count is not None and count != expected_count):
                    raise ValueError("Il conteggio delle parti InvenTree è cambiato durante la lettura.")
                expected_count = count
            if data.get("next") and (not isinstance(data["next"], str) or not rows):
                raise ValueError("Paginazione InvenTree non valida.")
            url = urljoin(url, data["next"]) if data.get("next") else ""
        else:
            raise ValueError("Formato risposta InvenTree non valido.")
        received += len(rows)
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError("Record InvenTree non valido.")
            article = _article_from_inventree_part(row, base)
            if article:
                if article.barcode in codes:
                    raise ValueError(f"Codice duplicato dopo la normalizzazione ({article.barcode}). Correggi i dati in InvenTree.")
                codes.add(article.barcode)
                articles.append(article)
            else:
                skipped += 1
    if expected_count is not None and received != expected_count:
        raise ValueError("Importazione incompleta. Il numero di parti non corrisponde al totale InvenTree.")
    return ImportPlan(articles, skipped, len(seen)) if plan else articles


def import_from_csv_text(csv_text: str) -> list[Article]:
    reader = csv.DictReader(StringIO(csv_text))
    articles: list[Article] = []
    for row in reader:
        article = _article_from_mapping(row)
        if article:
            articles.append(article)
    return articles


def _article_from_inventree_part(row: dict, base: str = "") -> Article | None:
    metadata = row.get("metadata") if isinstance(row.get("metadata"), dict) else {}
    barcode = (_first(row, "barcode", "ean", "upc", "gtin", "isbn")
               or _first(metadata, "barcode", "ean", "upc", "gtin", "isbn")
               or _first(row, "IPN", "ipn", "MPN", "mpn", "SKU", "sku", "barcode_hash"))
    barcode = normalize_barcode(str(barcode))
    if not barcode:
        return None
    category = row.get("category_detail") or row.get("category")
    if isinstance(category, dict):
        category = _first(category, "name")
    manufacturer = row.get("manufacturer")
    if isinstance(manufacturer, dict):
        manufacturer = _first(manufacturer, "name")
    return Article(
        barcode=barcode,
        name=_first(row, "name", "full_name"),
        brand=_first(row, "manufacturer_name") or (manufacturer if isinstance(manufacturer, str) else ""),
        category=_first(row, "category_name") or (category if isinstance(category, str) else ""),
        provenance="InvenTree",
        price=_first(row, "pricing_min", "price"),
        currency=_first(row, "currency") or "EUR",
        description=_first(row, "description", "keywords"),
        image_url=urljoin(base + "/", _first(row, "thumbnail", "image")) if _first(row, "thumbnail", "image") else "",
        brand_image_url=_first(row, "brand_image_url"),
    )


def _article_from_mapping(row: dict) -> Article | None:
    barcode = normalize_barcode(_first(row, "barcode", "ean", "upc", "gtin", "isbn", "IPN", "ipn", "SKU", "sku"))
    if not barcode:
        return None
    return Article(
        barcode=barcode,
        name=_first(row, "name", "full_name", "title") or "Imported article",
        brand=_first(row, "brand", "manufacturer", "manufacturer_name"),
        category=_first(row, "category", "category_name"),
        provenance=_first(row, "provenance", "origin") or "CSV/InvenTree",
        price=_first(row, "price", "pricing_min"),
        currency=_first(row, "currency") or "EUR",
        description=_first(row, "description", "keywords"),
        image_url=_first(row, "image_url", "thumbnail", "image"),
        brand_image_url=_first(row, "brand_image_url"),
    )


def _first(mapping: dict, *keys: str) -> str:
    for key in keys:
        value = mapping.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""
