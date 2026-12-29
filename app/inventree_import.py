from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import asdict, dataclass
from io import StringIO
from urllib.parse import urljoin, urlsplit

import requests

from .catalog import Article, normalize_barcode


@dataclass
class ImportPlan:
    articles: list[Article]
    skipped: int
    pages: int

    def summary(self, existing):
        codes = [item.barcode for item in self.articles]
        updated = sum(code in existing for code in codes)
        digest = hashlib.sha256(json.dumps(
            [(asdict(item), item.barcode in existing) for item in self.articles], sort_keys=True
        ).encode()).hexdigest()
        return dict(created=len(codes)-updated, updated=updated, skipped=self.skipped, pages=self.pages,
                    revision=digest, sample=[dict(code=item.barcode, name=item.name,
                    update=item.barcode in existing) for item in self.articles[:10]])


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
    url = f"{base}/api/part/"
    articles: list[Article] = []
    while url:
        page = urlsplit(url)
        if (page.scheme, page.netloc) != (origin.scheme, origin.netloc):
            raise ValueError("Paginazione InvenTree fuori dal server configurato.")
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
        data = response.json()
        if isinstance(data, list):
            rows = data
            url = ""
        elif isinstance(data, dict) and isinstance(data.get("results"), list):
            rows = data["results"]
            url = urljoin(url, data["next"]) if data.get("next") else ""
        else:
            raise ValueError("Formato risposta InvenTree non valido.")
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError("Record InvenTree non valido.")
            article = _article_from_inventree_part(row)
            if article:
                if article.barcode in codes:
                    raise ValueError(f"Codice duplicato dopo la normalizzazione ({article.barcode}). Correggi i dati in InvenTree.")
                codes.add(article.barcode)
                articles.append(article)
            else:
                skipped += 1
    return ImportPlan(articles, skipped, len(seen)) if plan else articles


def import_from_csv_text(csv_text: str) -> list[Article]:
    reader = csv.DictReader(StringIO(csv_text))
    articles: list[Article] = []
    for row in reader:
        article = _article_from_mapping(row)
        if article:
            articles.append(article)
    return articles


def _article_from_inventree_part(row: dict) -> Article | None:
    metadata = row.get("metadata") if isinstance(row.get("metadata"), dict) else {}
    barcode = (_first(row, "barcode", "ean", "upc", "gtin", "isbn")
               or _first(metadata, "barcode", "ean", "upc", "gtin", "isbn")
               or _first(row, "IPN", "ipn", "MPN", "mpn", "SKU", "sku", "barcode_hash"))
    barcode = normalize_barcode(str(barcode))
    if not barcode:
        return None
    return Article(
        barcode=barcode,
        name=str(row.get("name") or row.get("full_name") or "InvenTree Part"),
        brand=str(row.get("manufacturer") or row.get("manufacturer_name") or ""),
        category=str(row.get("category_name") or row.get("category") or ""),
        provenance="InvenTree",
        price=str(row.get("pricing_min") or row.get("price") or ""),
        currency="EUR",
        description=str(row.get("description") or row.get("keywords") or ""),
        image_url=str(row.get("thumbnail") or row.get("image") or ""),
        brand_image_url=str(row.get("brand_image_url") or ""),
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
        if value not in (None, ""):
            return str(value).strip()
    return ""
