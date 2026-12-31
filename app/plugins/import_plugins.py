from __future__ import annotations

from app.catalog import Article
from app.db import get_config
from app.inventree_import import import_from_csv_text, import_from_inventree_api

from .base import PluginInfo


class InvenTreeImportPlugin:
    info = PluginInfo("inventree", "import", "Import articoli da InvenTree tramite REST API")

    def enabled(self) -> bool:
        return get_config("plugin.import.inventree.enabled", "1") == "1"

    def import_items(self, **kwargs):
        if kwargs.get("plan") or kwargs.get("full"):
            from app.inventree_inventory import read_inventory
            return read_inventory(kwargs["base_url"], kwargs["token"], kwargs.get("stock",True), kwargs.get("photos",True), catalog=not kwargs.get("full"))
        return import_from_inventree_api(kwargs["base_url"], kwargs["token"], plan=kwargs.get("plan", False))


class CsvImportPlugin:
    info = PluginInfo("csv", "import", "Import articoli da CSV")

    def enabled(self) -> bool:
        return get_config("plugin.import.csv.enabled", "1") == "1"

    def import_items(self, **kwargs) -> list[Article]:
        return import_from_csv_text(kwargs["csv_text"])
