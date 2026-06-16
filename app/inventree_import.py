from __future__ import annotations

import csv
from io import StringIO
from typing import Iterable

import requests

from .catalog import Article, normalize_barcode


def import_from_inventree_api(base_url: str, token: str, timeout: float = 15) -> list[Article]:
    """Import Part records from an InvenTree server via REST API.

    The function reads /api/part/ and maps common InvenTree fields to Store
    Organizer fields. Barcode data may be in barcode_hash, IPN, MPN, SKU or
    custom metadata, depending on the InvenTree setup.
    """
    base = base_url.rstrip("/")
    headers = {"Authorization": f"Token {token}", "Accept": "application/json"}
    url = f"{base}/api/part/"
    articles: list[Article] = []
    while url:
        response = requests.get(url, headers=headers, timeout=timeout)
        response.raise_for_status()
        data = response.json()
        if isinstance(data, list):
            rows = data
            url = ""
        else:
            rows = data.get("results") or []
            url = data.get("next") or ""
        for row in rows:
            article = _article_from_inventree_part(row)
            if article:
                articles.append(article)
    return articles


def import_from_csv_text(csv_text: str) -> list[Article]:
    reader = csv.DictReader(StringIO(csv_text))
    articles: list[Article] = []
    for row in reader:
        article = _article_from_mapping(row)
        if article:
            articles.append(article)
    return articles


def _article_from_inventree_part(row: dict) -> Article | None:
    metadata = row.get("metadata") or {}
    barcode = _first(row, "barcode", "barcode_hash", "IPN", "ipn", "MPN", "mpn", "SKU", "sku")
    if not barcode:
        barcode = _first(metadata, "barcode", "ean", "upc", "gtin", "isbn")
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
