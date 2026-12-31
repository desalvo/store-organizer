from __future__ import annotations

import csv
import hashlib
import json
import re
from dataclasses import asdict, dataclass, replace
from io import StringIO
from urllib.parse import urljoin, urlsplit

import requests

from .catalog import Article, normalize_barcode
from .i18n import tr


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


def read_pages(base_url, token, resource, timeout=15, *, options="", optional=False):
    """Use only the original API origin and resource, including on subsequent pages."""
    base = base_url.rstrip("/")
    origin = urlsplit(base)
    if origin.scheme not in {"https", "http"} or not origin.hostname or origin.username is not None or origin.query or origin.fragment:
        raise ValueError(tr("URL InvenTree non valido."))
    seen = set()
    headers = {"Authorization": f"Token {token}", "Accept": "application/json"}
    url = f"{base}/api/{resource}/?limit=100{options}"
    expected_count = None
    received = 0
    records = []
    while url:
        page = urlsplit(url)
        if (page.scheme, page.netloc) != (origin.scheme, origin.netloc):
            raise ValueError(tr("Paginazione InvenTree fuori dal server configurato."))
        if page.path != origin.path + f"/api/{resource}/" or page.fragment:
            raise ValueError(tr("Percorso di paginazione InvenTree non valido."))
        if url in seen or len(seen) >= 1000:
            raise ValueError(tr("Paginazione InvenTree ciclica o oltre 1000 pagine."))
        seen.add(url)
        response = requests.get(url, headers=headers, timeout=timeout, allow_redirects=False)
        if 300 <= response.status_code < 400:
            raise ValueError(tr("Usare l’URL diretto di InvenTree senza reindirizzamenti."))
        if optional and response.status_code in (403, 404):
            return None, 0
        if response.status_code in (401, 403):
            raise ValueError(tr('Accesso InvenTree negato. Controlla il token e i permessi su {}.', resource))
        if response.status_code == 404:
            raise ValueError(tr("Endpoint non trovato. Usa l’URL base di InvenTree, senza /api/part/."))
        response.raise_for_status()
        try:
            data = response.json()
        except ValueError as exc:
            raise ValueError(tr("Il server InvenTree non ha restituito JSON valido.")) from exc
        if isinstance(data, list):
            rows = data
            url = ""
        elif isinstance(data, dict) and isinstance(data.get("results"), list):
            rows = data["results"]
            count = data.get("count")
            if count is not None:
                if type(count) is not int or count < 0 or (expected_count is not None and count != expected_count):
                    raise ValueError(tr("Il conteggio delle parti InvenTree è cambiato durante la lettura."))
                expected_count = count
            if data.get("next") and (not isinstance(data["next"], str) or not rows):
                raise ValueError(tr("Paginazione InvenTree non valida."))
            url = urljoin(url, data["next"]) if data.get("next") else ""
        else:
            raise ValueError(tr("Formato risposta InvenTree non valido."))
        received += len(rows)
        if any(not isinstance(row, dict) for row in rows):
            raise ValueError(tr("Record InvenTree non valido."))
        records.extend(rows)
    if expected_count is not None and received != expected_count:
        raise ValueError(tr("Importazione incompleta. Il numero di parti non corrisponde al totale InvenTree."))
    ids = [str(row["pk"]) for row in records if row.get("pk") is not None]
    if len(set(ids)) != len(ids):
        raise ValueError(tr('Record duplicato nella paginazione di {}. Ripeti l’anteprima.', resource))
    return records, len(seen)


def import_from_inventree_api(base_url: str, token: str, timeout: float = 15, *, plan=False):
    """Keep the original single-resource integration available for catalog-only clients."""
    rows, pages = read_pages(base_url, token, "part", timeout)
    codes = set()
    skipped = 0
    articles = []
    for row in rows:
        article = _article_from_inventree_part(row, base_url.rstrip("/"))
        if not article:
            skipped += 1
            continue
        if article.barcode in codes:
            raise ValueError(tr('Codice duplicato dopo la normalizzazione ({}). Correggi i dati in InvenTree.', article.barcode))
        codes.add(article.barcode)
        articles.append(article)
    return ImportPlan(articles, skipped, pages) if plan else articles


def import_from_csv_text(csv_text: str) -> list[Article]:
    reader = csv.DictReader(StringIO(csv_text))
    articles: list[Article] = []
    for row in reader:
        article = _article_from_mapping(row)
        if article:
            articles.append(article)
    return articles


def is_blank_image(value):
    # InvenTree returns a shared static thumbnail even for parts without images.
    if not value:
        return False
    try:
        path = "/" + urlsplit(value).path.lstrip("/")
    except ValueError:
        return False
    return path.endswith(("/static/img/blank_image.thumbnail.png", "/static/img/blank_image.png"))


def media_files(row, *fields):
    return [value for name in fields if (value := _first(row,name)) and not is_blank_image(value)]


def technical_code(row):
    """Some API clients expose the opaque identifier as a generic barcode."""
    field = _first(row, "barcode_hash")
    if not field:
        barcode = _first(row, "barcode")
        if re.fullmatch(r"[a-fA-F0-9]{32,128}", barcode):
            field = barcode
    return normalize_barcode(field)


def product_code(row):
    """Preserve the human spelling separately from the normalized database key."""
    metadata = row.get("metadata") if isinstance(row.get("metadata"), dict) else {}
    technical = technical_code(row)
    for source, keys in (("IPN", ("IPN","ipn","product_code","part_number","article_code")),
                         ("MPN", ("MPN","mpn","manufacturer_part_number")),
                         ("SKU", ("SKU","sku","supplier_code")),
                         ("GTIN", ("gtin","ean","upc","isbn","barcode"))):
        for record in (row,metadata):
            for field in keys:
                value = record.get(field)
                if isinstance(value, (str,int)) and not isinstance(value,bool):
                    raw = str(value).strip()
                    code = normalize_barcode(raw)
                    if code and (source != "GTIN" or code != technical) and not raw.startswith(("{","[","http:","https:")):
                        return raw, source
    pk = _first(row, "pk")
    return ("INV-" + pk, "InvenTree") if pk.isdecimal() else ("", "")


def _article_from_inventree_part(row: dict, base: str = "") -> Article | None:
    images = media_files(row, "image", "thumbnail", "image_url")
    barcode = normalize_barcode(product_code(row)[0])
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
        image_url=urljoin(base + "/", images[0]) if images else "",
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
