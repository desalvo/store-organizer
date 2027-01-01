from __future__ import annotations

from urllib.parse import quote_plus

from app.code_utils import parse_code_payload
from app.db import get_config
from app.external_services import ExternalLookupService, LookupResult

from .registry import removed
from .marketplaces import MarketplacePlugin, SHOPS, is_part_number
from .equipment import EquipmentPlugin, EQUIPMENT, amazon_url
from .product_codes import ProductCodePlugin, CATALOGUES, LINKS
from .import_plugins import CsvImportPlugin, InvenTreeImportPlugin
from .lookup_plugins import BarcodeFinderApiLookupPlugin, BarcodeFinderWebLookupPlugin, BarcodeLookupPlugin, DuckDuckGoInstantAnswerPlugin, DynamsoftUpcLookupPlugin, EanSearchWebLookupPlugin, GoUpcWebLookupPlugin, GoogleWebSearchLinkPlugin, Gs1VerifiedLookupPlugin, OpenFoodFactsLookupPlugin, OpenGtinDbLookupPlugin, ScanbotEanLookupPlugin, ShoppingScraperGtinFreeLookupPlugin, UpcItemDbLookupPlugin, WikidataGtinLookupPlugin
from ..i18n import tr


class PluginManager:
    def __init__(self) -> None:
        self.lookup_service = ExternalLookupService()
        self.lookup_plugins = [
            EquipmentPlugin(self.lookup_service,"icecat"),
            *(ProductCodePlugin(self.lookup_service,key) for key in CATALOGUES if key!="goupc_api"),
            EquipmentPlugin(self.lookup_service,"amazon_sp"),
            EquipmentPlugin(self.lookup_service,"keepa"),
            EquipmentPlugin(self.lookup_service,"amazon_it"),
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
            ProductCodePlugin(self.lookup_service, "goupc_api"),
            BarcodeLookupPlugin(self.lookup_service),
            DuckDuckGoInstantAnswerPlugin(self.lookup_service),
            GoogleWebSearchLinkPlugin(self.lookup_service),
            *(MarketplacePlugin(key) for key in SHOPS),
        ]
        self.import_plugins = [InvenTreeImportPlugin(), CsvImportPlugin()]

    def list_plugins(self) -> list[dict]:
        plugins = []
        missing = removed()
        for plugin in [*self.lookup_plugins, *self.import_plugins]:
            info = plugin.info
            plugins.append({
                "name": info.name,
                "type": info.plugin_type,
                "description": info.description,
                "installed": info.name not in missing,
                "enabled": info.name not in missing and bool(plugin.enabled()),
            })
        return plugins

    def lookup(self, value: str) -> tuple[dict[str, str], list[LookupResult]]:
        parsed = parse_code_payload(value)
        if parsed["type"] == "barcode":
            parsed["raw"] = parsed["value"]
        if parsed["type"] == "empty":
            return parsed, [LookupResult(False, "validation", error=tr("Codice vuoto o non valido"))]
        results: list[LookupResult] = []
        missing = removed()
        for plugin in self.lookup_plugins:
            if plugin.info.name in missing or not plugin.enabled():
                continue
            if parsed["type"]=="asin" and plugin.info.name not in EQUIPMENT:
                continue
            supports = getattr(plugin, "supports", lambda payload: payload.get("type") == "barcode")
            if not supports(parsed):
                continue
            result = plugin.lookup(parsed)
            results.append(result)
            if result.found:
                break
        if not results:
            results.append(LookupResult(False, "plugin-manager", error=tr("Nessun plugin lookup abilitato")))
        return parsed, results


    def search_links(self, value: str) -> list[dict[str, str]]:
        """Return human-verification links for every enabled lookup plugin.

        Automated providers do not always expose a browser-friendly search page,
        but operators still need a per-provider verification link when automatic
        lookup by article name fails. This method builds deterministic manual
        links without performing network calls.
        """
        parsed = parse_code_payload(value)
        if parsed["type"] == "barcode":
            parsed["raw"] = parsed["value"]
        if parsed["type"] == "empty":
            return []
        links: list[dict[str, str]] = []
        seen: set[str] = set()
        missing = removed()
        for plugin in self.lookup_plugins:
            if plugin.info.name in missing or not plugin.enabled():
                continue
            info = plugin.info
            if info.name in EQUIPMENT and info.name!="amazon_it":
                continue
            query = parsed
            if (info.name in SHOPS or info.name == "amazon_it") and is_part_number(value.strip()):
                if info.name != "amazon_it" or parsed["type"] != "asin":
                    query = dict(type="pn", value=value.strip())
            if info.name in (CATALOGUES | EQUIPMENT | SHOPS) and not plugin.supports(query):
                continue
            url = _manual_search_url(info.name, query)
            if not url or url in seen:
                continue
            seen.add(url)
            links.append({"plugin": info.name, "source": _PLUGIN_DISPLAY_NAMES.get(info.name, info.name), "search_url": url})
        return links

    def import_items(self, plugin_name: str, **kwargs):
        for plugin in self.import_plugins:
            if plugin.info.name == plugin_name and plugin_name not in removed() and plugin.enabled():
                return plugin.import_items(**kwargs)
        raise ValueError(tr('Plugin di import non disponibile: {}', plugin_name))


_PLUGIN_DISPLAY_NAMES = {
    **{key:shop.name for key,shop in SHOPS.items()},
    **{k:v[0] for k,v in (CATALOGUES | EQUIPMENT).items()},
    "wikidata_gtin": "Wikidata GTIN",
    "opengtindb": "Open EAN/GTIN DB",
    "upcitemdb": "UPCitemdb",
    "barcodefinder_api": "BarcodeFinder API",
    "barcodefinder_web": "BarcodeFinder Web",
    "shoppingscraper_gtin_free": "ShoppingScraper GTIN Free",
    "dynamsoft_upc_lookup": "Dynamsoft UPC/EAN Lookup",
    "eansearch_web": "EAN-Search.org",
    "scanbot_ean_lookup": "Scanbot EAN/UPC Lookup",
    "gs1_verified": "Verified by GS1",
    "goupc_web": "Go-UPC Web",
    "openfoodfacts": "Open Food Facts",
    "barcodelookup": "Barcode Lookup",
    "duckduckgo_instant_answer": "DuckDuckGo Instant Answer",
    "google_web_search": "Google Web Search",
}


def _format_url(template: str, parsed: dict[str, str]) -> str:
    raw = parsed.get("raw") or parsed.get("value") or ""
    value = parsed.get("value") or raw
    return template.format(
        barcode=quote_plus(value),
        ean=quote_plus(value),
        gtin=quote_plus(value),
        upc=quote_plus(value),
        value=quote_plus(value),
        raw=quote_plus(raw),
        query=quote_plus(raw),
        type=quote_plus(parsed.get("type", "")),
    )


def _manual_search_url(plugin_name: str, parsed: dict[str, str]) -> str:
    raw = parsed.get("raw") or parsed.get("value") or ""
    value = parsed.get("value") or raw
    quoted_value = quote_plus(value)
    if plugin_name in SHOPS:
        return SHOPS[plugin_name].search_url(value)
    if plugin_name=="amazon_it":
        return amazon_url(parsed)
    templates = {
        **LINKS,
        "wikidata_gtin": "https://www.wikidata.org/w/index.php?search={raw}",
        "opengtindb": "https://opengtindb.org/?ean={barcode}&cmd=query",
        "upcitemdb": "https://www.upcitemdb.com/upc/{barcode}",
        "barcodefinder_api": get_config("provider.barcodefinder.endpoint", "https://api.barcodefinder.info/v1/barcodes/{barcode}") or "https://api.barcodefinder.info/v1/barcodes/{barcode}",
        "barcodefinder_web": get_config("provider.barcodefinder_web.url", "https://www.barcodefinder.info/{barcode}") or "https://www.barcodefinder.info/{barcode}",
        "shoppingscraper_gtin_free": get_config("provider.shoppingscraper.url", "https://shoppingscraper.com/tools/gtin-lookup?gtin={barcode}") or "https://shoppingscraper.com/tools/gtin-lookup?gtin={barcode}",
        "dynamsoft_upc_lookup": get_config("provider.dynamsoft.url", "https://www.dynamsoft.com/tools/upc-barcode-lookup/?barcode={barcode}") or "https://www.dynamsoft.com/tools/upc-barcode-lookup/?barcode={barcode}",
        "eansearch_web": get_config("provider.eansearch.url", "https://www.ean-search.org/?q={barcode}") or "https://www.ean-search.org/?q={barcode}",
        "scanbot_ean_lookup": get_config("provider.scanbot.url", "https://scanbot.io/lookup-tool/?barcode={barcode}") or "https://scanbot.io/lookup-tool/?barcode={barcode}",
        "gs1_verified": get_config("provider.gs1_verified.url", "https://www.gs1.org/services/verified-by-gs1?gtin={barcode}") or "https://www.gs1.org/services/verified-by-gs1?gtin={barcode}",
        "goupc_web": get_config("provider.goupc.url", "https://go-upc.com/search?q={barcode}") or "https://go-upc.com/search?q={barcode}",
        "openfoodfacts": "https://world.openfoodfacts.org/cgi/search.pl?search_terms={raw}&search_simple=1&action=process",
        "barcodelookup": "https://www.barcodelookup.com/{barcode}",
        "duckduckgo_instant_answer": "https://duckduckgo.com/?q={query}",
        "google_web_search": get_config("provider.google_web.base_url", "https://www.google.com/search?q={query}") or "https://www.google.com/search?q={query}",
    }
    template = templates.get(plugin_name, "")
    if not template:
        return ""
    if plugin_name == "duckduckgo_instant_answer":
        query_template = get_config("provider.duckduckgo.query_template", "{raw} product barcode") or "{raw} product barcode"
        rendered = query_template.format(value=value, raw=raw, type=parsed.get("type", ""))
        return template.format(query=quote_plus(rendered), raw=quote_plus(raw), value=quoted_value, barcode=quoted_value, type=quote_plus(parsed.get("type", "")))
    if plugin_name == "google_web_search":
        query_template = get_config("provider.google_web.query_template", "{raw} product") or "{raw} product"
        rendered = query_template.format(value=value, raw=raw, type=parsed.get("type", ""))
        return template.format(query=quote_plus(rendered), raw=quote_plus(raw), value=quoted_value, barcode=quoted_value, type=quote_plus(parsed.get("type", "")))
    return _format_url(template, parsed)
