from __future__ import annotations

import csv
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

from .paths import project_path
from .i18n import tr


@dataclass(frozen=True)
class Article:
    barcode: str
    name: str
    brand: str = ""
    category: str = ""
    provenance: str = ""
    price: str = ""
    currency: str = "EUR"
    description: str = ""
    image_url: str = ""
    brand_image_url: str = ""


class Catalog:
    """Simple file-backed article catalog.

    Supports JSON and CSV catalogs. Barcode readers that work as keyboard input
    normally paste/type the code and send Enter, so the web UI can reuse the
    same text field used for manual input.
    """

    def __init__(self, path: str | os.PathLike[str] | None = None) -> None:
        self.path = project_path(path or os.getenv("SO_CATALOG_PATH", "data/articles.json"))
        self._items: dict[str, Article] = {}
        self.reload()

    def reload(self) -> None:
        if not self.path.exists():
            self._items = {}
            return
        suffix = self.path.suffix.lower()
        if suffix == ".json":
            self._items = self._load_json(self.path)
        elif suffix == ".csv":
            self._items = self._load_csv(self.path)
        else:
            raise ValueError(tr('Unsupported catalog format: {}', self.path.suffix))

    def get(self, barcode: str) -> Optional[Article]:
        normalized = normalize_barcode(barcode)
        return self._items.get(normalized)

    def all(self) -> list[dict[str, str]]:
        return [asdict(item) for item in sorted(self._items.values(), key=lambda item: item.name.lower())]

    @staticmethod
    def _load_json(path: Path) -> dict[str, Article]:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            raise ValueError(tr("JSON catalog must contain a list of articles"))
        items: dict[str, Article] = {}
        for row in data:
            article = _article_from_mapping(row)
            items[article.barcode] = article
        return items

    @staticmethod
    def _load_csv(path: Path) -> dict[str, Article]:
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            items: dict[str, Article] = {}
            for row in reader:
                article = _article_from_mapping(row)
                items[article.barcode] = article
            return items


def normalize_barcode(value: str) -> str:
    return "".join(ch for ch in (value or "").strip() if ch.isalnum())


def _article_from_mapping(row: dict) -> Article:
    barcode = normalize_barcode(str(row.get("barcode", "")))
    if not barcode:
        raise ValueError(tr("Article without barcode found in catalog"))
    return Article(
        barcode=barcode,
        name=str(row.get("name", "")).strip(),
        brand=str(row.get("brand", "")).strip(),
        category=str(row.get("category", "")).strip(),
        provenance=str(row.get("provenance", row.get("origin", ""))).strip(),
        price=str(row.get("price", "")).strip(),
        currency=str(row.get("currency", "EUR")).strip() or "EUR",
        description=str(row.get("description", "")).strip(),
        image_url=str(row.get("image_url", "")).strip(),
        brand_image_url=str(row.get("brand_image_url", "")).strip(),
    )
