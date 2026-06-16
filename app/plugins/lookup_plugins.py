from __future__ import annotations

import os

from app.db import get_config
from app.external_services import ExternalLookupService, LookupResult

from .base import PluginInfo


class WikidataGtinLookupPlugin:
    info = PluginInfo("wikidata_gtin", "lookup", "Lookup libero tramite Wikidata GTIN, utile per prodotti tecnologici conosciuti")

    def __init__(self, service: ExternalLookupService) -> None:
        self.service = service

    def enabled(self) -> bool:
        return get_config("provider.wikidata.enabled", "1") == "1"

    def lookup(self, parsed: dict[str, str]) -> LookupResult:
        return self.service._lookup_wikidata_gtin(parsed)


class OpenGtinDbLookupPlugin:
    info = PluginInfo("opengtindb", "lookup", "Lookup libero tramite Open EAN/GTIN Database")

    def __init__(self, service: ExternalLookupService) -> None:
        self.service = service

    def enabled(self) -> bool:
        return get_config("provider.opengtindb.enabled", "1") == "1"

    def lookup(self, parsed: dict[str, str]) -> LookupResult:
        return self.service._lookup_open_gtin_db(parsed)


class UpcItemDbLookupPlugin:
    info = PluginInfo("upcitemdb", "lookup", "Lookup generalista UPC/EAN tramite endpoint trial pubblico UPCitemdb")

    def __init__(self, service: ExternalLookupService) -> None:
        self.service = service

    def enabled(self) -> bool:
        return get_config("provider.upcitemdb.enabled", "1") == "1"

    def lookup(self, parsed: dict[str, str]) -> LookupResult:
        return self.service._lookup_upcitemdb(parsed)




class BarcodeFinderApiLookupPlugin:
    info = PluginInfo("barcodefinder_api", "lookup", "Lookup UPC/EAN tramite BarcodeFinder API pubblica/free configurabile")

    def __init__(self, service: ExternalLookupService) -> None:
        self.service = service

    def enabled(self) -> bool:
        return get_config("provider.barcodefinder.enabled", "1") == "1"

    def lookup(self, parsed: dict[str, str]) -> LookupResult:
        return self.service._lookup_barcodefinder_api(parsed)


class BarcodeFinderWebLookupPlugin:
    info = PluginInfo("barcodefinder_web", "lookup", "Link manuale BarcodeFinder gratuito per UPC/EAN/GTIN")

    def __init__(self, service: ExternalLookupService) -> None:
        self.service = service

    def enabled(self) -> bool:
        return get_config("provider.barcodefinder_web.enabled", "1") == "1"

    def lookup(self, parsed: dict[str, str]) -> LookupResult:
        return self.service._lookup_barcodefinder_web_link(parsed)


class ShoppingScraperGtinFreeLookupPlugin:
    info = PluginInfo("shoppingscraper_gtin_free", "lookup", "Link manuale ShoppingScraper GTIN free per UPC/EAN/GTIN")

    def __init__(self, service: ExternalLookupService) -> None:
        self.service = service

    def enabled(self) -> bool:
        return get_config("provider.shoppingscraper.enabled", "1") == "1"

    def lookup(self, parsed: dict[str, str]) -> LookupResult:
        return self.service._lookup_shoppingscraper_gtin_link(parsed)


class DynamsoftUpcLookupPlugin:
    info = PluginInfo("dynamsoft_upc_lookup", "lookup", "Link manuale Dynamsoft UPC/EAN Lookup gratuito")

    def __init__(self, service: ExternalLookupService) -> None:
        self.service = service

    def enabled(self) -> bool:
        return get_config("provider.dynamsoft.enabled", "1") == "1"

    def lookup(self, parsed: dict[str, str]) -> LookupResult:
        return self.service._lookup_dynamsoft_upc_link(parsed)




class EanSearchWebLookupPlugin:
    info = PluginInfo("eansearch_web", "lookup", "Link manuale EAN-Search.org per EAN/GTIN/UPC/ISBN")

    def __init__(self, service: ExternalLookupService) -> None:
        self.service = service

    def enabled(self) -> bool:
        return get_config("provider.eansearch.enabled", "1") == "1"

    def lookup(self, parsed: dict[str, str]) -> LookupResult:
        return self.service._lookup_ean_search_web_link(parsed)


class ScanbotEanLookupPlugin:
    info = PluginInfo("scanbot_ean_lookup", "lookup", "Link manuale Scanbot EAN/UPC/GTIN Lookup gratuito")

    def __init__(self, service: ExternalLookupService) -> None:
        self.service = service

    def enabled(self) -> bool:
        return get_config("provider.scanbot.enabled", "1") == "1"

    def lookup(self, parsed: dict[str, str]) -> LookupResult:
        return self.service._lookup_scanbot_ean_link(parsed)


class Gs1VerifiedLookupPlugin:
    info = PluginInfo("gs1_verified", "lookup", "Link manuale Verified by GS1 per verifica GTIN/EAN/UPC")

    def __init__(self, service: ExternalLookupService) -> None:
        self.service = service

    def enabled(self) -> bool:
        return get_config("provider.gs1_verified.enabled", "1") == "1"

    def lookup(self, parsed: dict[str, str]) -> LookupResult:
        return self.service._lookup_gs1_verified_link(parsed)


class GoUpcWebLookupPlugin:
    info = PluginInfo("goupc_web", "lookup", "Link manuale Go-UPC per EAN/UPC/ISBN")

    def __init__(self, service: ExternalLookupService) -> None:
        self.service = service

    def enabled(self) -> bool:
        return get_config("provider.goupc.enabled", "1") == "1"

    def lookup(self, parsed: dict[str, str]) -> LookupResult:
        return self.service._lookup_go_upc_link(parsed)


class OpenFoodFactsLookupPlugin:
    info = PluginInfo("openfoodfacts", "lookup", "Lookup prodotti alimentari tramite Open Food Facts")

    def __init__(self, service: ExternalLookupService) -> None:
        self.service = service

    def enabled(self) -> bool:
        return get_config("provider.openfoodfacts.enabled", "1") == "1"

    def lookup(self, parsed: dict[str, str]) -> LookupResult:
        return self.service._lookup_open_food_facts(parsed)


class BarcodeLookupPlugin:
    info = PluginInfo("barcodelookup", "lookup", "Lookup opzionale tramite Barcode Lookup API, richiede chiave")

    def __init__(self, service: ExternalLookupService) -> None:
        self.service = service

    def enabled(self) -> bool:
        return get_config("provider.barcodelookup.enabled", "0") == "1" and bool(get_config("provider.barcodelookup.api_key") or os.getenv("SDR_BARCODE_LOOKUP_API_KEY"))

    def lookup(self, parsed: dict[str, str]) -> LookupResult:
        return self.service._lookup_barcode_lookup(parsed)


class DuckDuckGoInstantAnswerPlugin:
    info = PluginInfo("duckduckgo_instant_answer", "lookup", "Lookup articoli tramite DuckDuckGo Instant Answer API, senza API key e senza scraping")

    def __init__(self, service: ExternalLookupService) -> None:
        self.service = service

    def enabled(self) -> bool:
        return get_config("provider.duckduckgo.enabled", "1") == "1"

    def supports(self, parsed: dict[str, str]) -> bool:
        return parsed.get("type") != "empty"

    def lookup(self, parsed: dict[str, str]) -> LookupResult:
        return self.service._lookup_duckduckgo_instant_answer(parsed)


class GoogleWebSearchLinkPlugin:
    info = PluginInfo("google_web_search", "lookup", "Google Search senza Custom Search Engine: genera link manuale e supporta rilevamento EAN/GTIN assistito")

    def __init__(self, service: ExternalLookupService) -> None:
        self.service = service

    def enabled(self) -> bool:
        return get_config("provider.google_web.enabled", "0") == "1"

    def supports(self, parsed: dict[str, str]) -> bool:
        return parsed.get("type") != "empty"

    def lookup(self, parsed: dict[str, str]) -> LookupResult:
        return self.service._lookup_google_web_search(parsed)
