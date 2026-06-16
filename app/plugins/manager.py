from __future__ import annotations

from app.code_utils import parse_code_payload
from app.external_services import ExternalLookupService, LookupResult

from .import_plugins import CsvImportPlugin, InvenTreeImportPlugin
from .lookup_plugins import BarcodeFinderApiLookupPlugin, BarcodeFinderWebLookupPlugin, BarcodeLookupPlugin, DuckDuckGoInstantAnswerPlugin, DynamsoftUpcLookupPlugin, EanSearchWebLookupPlugin, GoUpcWebLookupPlugin, GoogleWebSearchLinkPlugin, Gs1VerifiedLookupPlugin, OpenFoodFactsLookupPlugin, OpenGtinDbLookupPlugin, ScanbotEanLookupPlugin, ShoppingScraperGtinFreeLookupPlugin, UpcItemDbLookupPlugin, WikidataGtinLookupPlugin


class PluginManager:
    def __init__(self) -> None:
        self.lookup_service = ExternalLookupService()
        self.lookup_plugins = [
            WikidataGtinLookupPlugin(self.lookup_service),
            OpenGtinDbLookupPlugin(self.lookup_service),
            UpcItemDbLookupPlugin(self.lookup_service),
            BarcodeFinderApiLookupPlugin(self.lookup_service),
            OpenFoodFactsLookupPlugin(self.lookup_service),
            BarcodeFinderWebLookupPlugin(self.lookup_service),
            ShoppingScraperGtinFreeLookupPlugin(self.lookup_service),
            DynamsoftUpcLookupPlugin(self.lookup_service),
            EanSearchWebLookupPlugin(self.lookup_service),
            ScanbotEanLookupPlugin(self.lookup_service),
            Gs1VerifiedLookupPlugin(self.lookup_service),
            GoUpcWebLookupPlugin(self.lookup_service),
            BarcodeLookupPlugin(self.lookup_service),
            DuckDuckGoInstantAnswerPlugin(self.lookup_service),
            GoogleWebSearchLinkPlugin(self.lookup_service),
        ]
        self.import_plugins = [InvenTreeImportPlugin(), CsvImportPlugin()]

    def list_plugins(self) -> list[dict]:
        plugins = []
        for plugin in [*self.lookup_plugins, *self.import_plugins]:
            info = plugin.info
            plugins.append({
                "name": info.name,
                "type": info.plugin_type,
                "description": info.description,
                "enabled": bool(plugin.enabled()),
            })
        return plugins

    def lookup(self, value: str) -> tuple[dict[str, str], list[LookupResult]]:
        parsed = parse_code_payload(value)
        if parsed["type"] == "empty":
            return parsed, [LookupResult(False, "validation", error="Codice vuoto o non valido")]
        results: list[LookupResult] = []
        for plugin in self.lookup_plugins:
            if not plugin.enabled():
                continue
            supports = getattr(plugin, "supports", lambda payload: payload.get("type") == "barcode")
            if not supports(parsed):
                continue
            result = plugin.lookup(parsed)
            results.append(result)
            if result.found:
                break
        if not results:
            results.append(LookupResult(False, "plugin-manager", error="Nessun plugin lookup abilitato"))
        return parsed, results

    def import_items(self, plugin_name: str, **kwargs):
        for plugin in self.import_plugins:
            if plugin.info.name == plugin_name and plugin.enabled():
                return plugin.import_items(**kwargs)
        raise ValueError(f"Plugin di import non disponibile: {plugin_name}")
