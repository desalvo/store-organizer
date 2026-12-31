from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from urllib.parse import quote_plus
from typing import Any, Optional

import requests

from .catalog import Article
from .code_utils import parse_code_payload
from .db import get_config
from .i18n import tr

DEFAULT_TIMEOUT = float(os.getenv("SO_LOOKUP_TIMEOUT", "5"))
USER_AGENT = os.getenv("SO_USER_AGENT", "StoreOrganizer/1.0 (+https://example.local; barcode lookup demo)")


@dataclass(frozen=True)
class LookupResult:
    found: bool
    source: str
    article: Optional[Article] = None
    error: str = ""
    raw_payload: object | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = {"found": self.found, "source": self.source, "error": self.error}
        if self.article is not None:
            payload["article"] = asdict(self.article)
        if isinstance(self.raw_payload, dict):
            payload["raw_payload"] = self.raw_payload
        return payload


class ExternalLookupService:
    """Barcode and QR-code lookup through free/public providers and optional APIs."""

    def __init__(self, timeout: float = DEFAULT_TIMEOUT) -> None:
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})

    def lookup(self, value: str) -> list[LookupResult]:
        parsed = parse_code_payload(value)
        if parsed["type"] == "empty":
            return [LookupResult(False, "validation", error=tr("Codice vuoto o non valido"))]
        if parsed["type"] != "barcode":
            return [LookupResult(False, "QR parser", error=tr('Payload QR non associabile a un GTIN/EAN/UPC: {}', parsed['type']))]

        providers = []
        if _enabled("provider.wikidata.enabled", "1"):
            providers.append(self._lookup_wikidata_gtin)
        if _enabled("provider.opengtindb.enabled", "1"):
            providers.append(self._lookup_open_gtin_db)
        if _enabled("provider.upcitemdb.enabled", "1"):
            providers.append(self._lookup_upcitemdb)
        if _enabled("provider.barcodefinder.enabled", "1"):
            providers.append(self._lookup_barcodefinder_api)
        if _enabled("provider.openfoodfacts.enabled", "1"):
            providers.append(self._lookup_open_food_facts)
        if _barcode_lookup_enabled():
            providers.append(self._lookup_barcode_lookup)

        results: list[LookupResult] = []
        for provider in providers:
            result = provider(parsed)
            results.append(result)
            if result.found:
                break
        if not results:
            results.append(LookupResult(False, "plugin-manager", error=tr("Nessun plugin lookup abilitato")))
        return results

    def _lookup_wikidata_gtin(self, parsed: dict[str, str]) -> LookupResult:
        barcode = parsed["value"]
        try:
            query = f'''
SELECT ?item ?itemLabel ?brandLabel ?manufacturerLabel ?classLabel ?image ?logo WHERE {{
  ?item wdt:P3962 "{barcode}".
  OPTIONAL {{ ?item wdt:P1716 ?brand. }}
  OPTIONAL {{ ?item wdt:P176 ?manufacturer. }}
  OPTIONAL {{ ?item wdt:P31 ?class. }}
  OPTIONAL {{ ?item wdt:P18 ?image. }}
  OPTIONAL {{ ?brand wdt:P154 ?logo. }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "it,en". }}
}}
LIMIT 5
'''
            response = self.session.get(
                "https://query.wikidata.org/sparql",
                params={"query": query, "format": "json"},
                headers={"Accept": "application/sparql-results+json", "User-Agent": USER_AGENT},
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()
            bindings = ((data.get("results") or {}).get("bindings") or [])
            if not bindings:
                return LookupResult(False, "Wikidata GTIN", raw_payload=data)
            row = bindings[0]
            article = Article(
                barcode=barcode,
                name=_binding(row, "itemLabel") or "Prodotto Wikidata",
                brand=_binding(row, "brandLabel") or _binding(row, "manufacturerLabel"),
                category=_binding(row, "classLabel"),
                provenance="Wikidata GTIN",
                description=_binding(row, "item"),
                image_url=_binding(row, "image"),
                brand_image_url=_binding(row, "logo"),
            )
            return LookupResult(True, "Wikidata GTIN", article=article, raw_payload=data)
        except Exception as exc:
            return LookupResult(False, "Wikidata GTIN", error=str(exc))

    def _lookup_open_gtin_db(self, parsed: dict[str, str]) -> LookupResult:
        barcode = parsed["value"]
        try:
            queryid = get_config("provider.opengtindb.queryid", os.getenv("SO_OPENGTINDB_QUERYID", "400000000")) or "400000000"
            response = self.session.get(
                "https://opengtindb.org/",
                params={"ean": barcode, "cmd": "query", "queryid": queryid},
                headers={"Accept": "text/plain", "User-Agent": USER_AGENT},
                timeout=self.timeout,
            )
            response.raise_for_status()
            text = response.text.strip()
            fields = _parse_opengtindb_text(text)
            if not fields or fields.get("error"):
                return LookupResult(False, "Open EAN/GTIN DB", error=fields.get("error", "not found"), raw_payload=text)
            name = fields.get("name") or fields.get("descr") or fields.get("description") or fields.get("product") or "Prodotto"
            brand = fields.get("vendor") or fields.get("manufacturer") or fields.get("brand") or ""
            article = Article(
                barcode=barcode,
                name=name,
                brand=brand,
                category=fields.get("category", ""),
                provenance="Open EAN/GTIN DB",
                description=text[:1000],
            )
            return LookupResult(True, "Open EAN/GTIN DB", article=article, raw_payload=text)
        except Exception as exc:
            return LookupResult(False, "Open EAN/GTIN DB", error=str(exc))

    def _lookup_upcitemdb(self, parsed: dict[str, str]) -> LookupResult:
        barcode = parsed["value"]
        try:
            url = "https://api.upcitemdb.com/prod/trial/lookup"
            response = self.session.get(url, params={"upc": barcode}, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()
            items = data.get("items") or []
            if not items:
                return LookupResult(False, "UPCitemdb", raw_payload=data)
            item = items[0]
            article = Article(
                barcode=barcode,
                name=str(item.get("title") or "Prodotto"),
                brand=str(item.get("brand") or ""),
                category=str(item.get("category") or ""),
                provenance="UPCitemdb",
                price=str(item.get("lowest_recorded_price") or ""),
                currency="EUR",
                description=str(item.get("description") or ""),
                image_url=_first(item, "images"),
            )
            return LookupResult(True, "UPCitemdb", article=article, raw_payload=data)
        except Exception as exc:
            return LookupResult(False, "UPCitemdb", error=str(exc))

    def _lookup_barcodefinder_api(self, parsed: dict[str, str]) -> LookupResult:
        barcode = parsed["value"]
        try:
            endpoint = get_config("provider.barcodefinder.endpoint", "https://api.barcodefinder.info/v1/barcodes/{barcode}") or "https://api.barcodefinder.info/v1/barcodes/{barcode}"
            url = endpoint.format(barcode=quote_plus(barcode), upc=quote_plus(barcode), gtin=quote_plus(barcode))
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()
            product = _first_dict(data, "product", "item", "data", "result") or data
            if isinstance(product, list):
                product = product[0] if product else {}
            if not isinstance(product, dict) or not product:
                return LookupResult(False, "BarcodeFinder API", raw_payload=data)
            name = _first(product, "title", "name", "product_name", "description")
            if not name:
                return LookupResult(False, "BarcodeFinder API", raw_payload=data)
            article = Article(
                barcode=barcode,
                name=str(name),
                brand=str(_first(product, "brand", "manufacturer", "brand_name") or ""),
                category=str(_first(product, "category", "categories", "type") or ""),
                provenance="BarcodeFinder API",
                description=str(_first(product, "description", "details", "summary") or ""),
                image_url=str(_first(product, "image", "image_url", "photo", "thumbnail") or _first(product, "images") or ""),
            )
            return LookupResult(True, "BarcodeFinder API", article=article, raw_payload=data)
        except Exception as exc:
            return LookupResult(False, "BarcodeFinder API", error=str(exc))

    def _lookup_barcodefinder_web_link(self, parsed: dict[str, str]) -> LookupResult:
        barcode = parsed.get("value") or parsed.get("raw", "")
        template = get_config("provider.barcodefinder_web.url", "https://www.barcodefinder.info/{barcode}") or "https://www.barcodefinder.info/{barcode}"
        search_url = template.format(barcode=quote_plus(barcode), upc=quote_plus(barcode), gtin=quote_plus(barcode))
        return LookupResult(False, "BarcodeFinder Web", error=tr("Provider pubblico manuale: aprire il link per verificare il risultato UPC/EAN."), raw_payload={"search_url": search_url})

    def _lookup_shoppingscraper_gtin_link(self, parsed: dict[str, str]) -> LookupResult:
        barcode = parsed.get("value") or parsed.get("raw", "")
        template = get_config("provider.shoppingscraper.url", "https://shoppingscraper.com/tools/gtin-lookup?gtin={barcode}") or "https://shoppingscraper.com/tools/gtin-lookup?gtin={barcode}"
        search_url = template.format(barcode=quote_plus(barcode), upc=quote_plus(barcode), gtin=quote_plus(barcode))
        return LookupResult(False, "ShoppingScraper GTIN Free", error=tr("Provider free manuale con quota gratuita limitata: aprire il link per verificare UPC/EAN/GTIN."), raw_payload={"search_url": search_url})

    def _lookup_dynamsoft_upc_link(self, parsed: dict[str, str]) -> LookupResult:
        barcode = parsed.get("value") or parsed.get("raw", "")
        template = get_config("provider.dynamsoft.url", "https://www.dynamsoft.com/tools/upc-barcode-lookup/?barcode={barcode}") or "https://www.dynamsoft.com/tools/upc-barcode-lookup/?barcode={barcode}"
        search_url = template.format(barcode=quote_plus(barcode), upc=quote_plus(barcode), gtin=quote_plus(barcode))
        return LookupResult(False, "Dynamsoft UPC/EAN Lookup", error=tr("Provider free manuale: aprire il link per verificare nome, produttore e immagine."), raw_payload={"search_url": search_url})


    def _lookup_ean_search_web_link(self, parsed: dict[str, str]) -> LookupResult:
        barcode = parsed.get("value") or parsed.get("raw", "")
        template = get_config("provider.eansearch.url", "https://www.ean-search.org/?q={barcode}") or "https://www.ean-search.org/?q={barcode}"
        search_url = template.format(barcode=quote_plus(barcode), ean=quote_plus(barcode), gtin=quote_plus(barcode), upc=quote_plus(barcode))
        return LookupResult(False, "EAN-Search.org", error=tr("Provider free/manuale: aprire il link per verificare EAN/GTIN/UPC/ISBN sul database pubblico."), raw_payload={"search_url": search_url})

    def _lookup_scanbot_ean_link(self, parsed: dict[str, str]) -> LookupResult:
        barcode = parsed.get("value") or parsed.get("raw", "")
        template = get_config("provider.scanbot.url", "https://scanbot.io/lookup-tool/?barcode={barcode}") or "https://scanbot.io/lookup-tool/?barcode={barcode}"
        search_url = template.format(barcode=quote_plus(barcode), ean=quote_plus(barcode), gtin=quote_plus(barcode), upc=quote_plus(barcode))
        return LookupResult(False, "Scanbot EAN/UPC Lookup", error=tr("Provider free manuale: aprire il link per verificare nome prodotto, produttore e immagine."), raw_payload={"search_url": search_url})

    def _lookup_gs1_verified_link(self, parsed: dict[str, str]) -> LookupResult:
        barcode = parsed.get("value") or parsed.get("raw", "")
        template = get_config("provider.gs1_verified.url", "https://www.gs1.org/services/verified-by-gs1?gtin={barcode}") or "https://www.gs1.org/services/verified-by-gs1?gtin={barcode}"
        search_url = template.format(barcode=quote_plus(barcode), ean=quote_plus(barcode), gtin=quote_plus(barcode), upc=quote_plus(barcode))
        return LookupResult(False, "Verified by GS1", error=tr("Provider free/manuale ufficiale GS1: aprire il link per verificare GTIN/EAN/UPC e dati aziendali disponibili."), raw_payload={"search_url": search_url})

    def _lookup_go_upc_link(self, parsed: dict[str, str]) -> LookupResult:
        barcode = parsed.get("value") or parsed.get("raw", "")
        template = get_config("provider.goupc.url", "https://go-upc.com/search?q={barcode}") or "https://go-upc.com/search?q={barcode}"
        search_url = template.format(barcode=quote_plus(barcode), ean=quote_plus(barcode), gtin=quote_plus(barcode), upc=quote_plus(barcode))
        return LookupResult(False, "Go-UPC Web", error=tr("Provider manuale: aprire il link per cercare dati prodotto e immagini via EAN/UPC/ISBN."), raw_payload={"search_url": search_url})

    def _lookup_open_food_facts(self, parsed: dict[str, str]) -> LookupResult:
        barcode = parsed["value"]
        try:
            url = f"https://world.openfoodfacts.org/api/v2/product/{barcode}.json"
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()
            if data.get("status") != 1:
                return LookupResult(False, "Open Food Facts", raw_payload=data)
            product = data.get("product") or {}
            article = Article(
                barcode=barcode,
                name=_first(product, "product_name", "generic_name", "abbreviated_product_name") or "Prodotto alimentare",
                brand=_first(product, "brands", "brand_owner"),
                category=_first(product, "categories", "pnns_groups_2", "pnns_groups_1"),
                provenance="Open Food Facts",
                price="",
                currency="EUR",
                description=_join_non_empty(_first(product, "quantity"), _first(product, "ingredients_text"), separator=" · "),
                image_url=_first(product, "image_front_url", "image_url"),
            )
            return LookupResult(True, "Open Food Facts", article=article, raw_payload=data)
        except Exception as exc:
            return LookupResult(False, "Open Food Facts", error=str(exc))

    def _lookup_barcode_lookup(self, parsed: dict[str, str]) -> LookupResult:
        barcode = parsed["value"]
        try:
            api_key = get_config("provider.barcodelookup.api_key") or os.environ["SO_BARCODE_LOOKUP_API_KEY"]
            url = "https://api.barcodelookup.com/v3/products"
            response = self.session.get(url, params={"barcode": barcode, "key": api_key}, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()
            products = data.get("products") or []
            if not products:
                return LookupResult(False, "Barcode Lookup", raw_payload=data)
            product = products[0]
            stores = product.get("stores") or []
            first_store = stores[0] if stores else {}
            article = Article(
                barcode=barcode,
                name=str(product.get("title") or "Prodotto"),
                brand=str(product.get("brand") or ""),
                category=str(product.get("category") or ""),
                provenance="Barcode Lookup",
                price=str(first_store.get("price") or ""),
                currency=str(first_store.get("currency") or "EUR"),
                description=str(product.get("description") or ""),
                image_url=_first(product, "images"),
            )
            return LookupResult(True, "Barcode Lookup", article=article, raw_payload=data)
        except Exception as exc:
            return LookupResult(False, "Barcode Lookup", error=str(exc))


    def _lookup_duckduckgo_instant_answer(self, parsed: dict[str, str]) -> LookupResult:
        """Lookup through the public DuckDuckGo Instant Answer API.

        DuckDuckGo Instant Answer is not a full search-results API; it can return
        zero-click answers, topic summaries and related topics. When a meaningful
        answer is present, Store Organizer maps it to an article. Otherwise it
        returns a manual DuckDuckGo search URL in diagnostics.
        """
        raw = parsed.get("raw", "") or parsed.get("value", "")
        value = parsed.get("value", raw)
        template = get_config("provider.duckduckgo.query_template", "{raw} product barcode") or "{raw} product barcode"
        query = template.format(value=value, raw=raw, type=parsed.get("type", ""))
        search_url = f"https://duckduckgo.com/?q={quote_plus(query)}"
        try:
            response = self.session.get(
                "https://api.duckduckgo.com/",
                params={"q": query, "format": "json", "no_redirect": "1", "no_html": "1", "skip_disambig": "1"},
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()
            candidate = _duckduckgo_candidate(data)
            if not candidate:
                return LookupResult(False, "DuckDuckGo Instant Answer", error=tr("Nessun Instant Answer utile; disponibile link ricerca manuale."), raw_payload={"query": query, "search_url": search_url, "api": "instant_answer"})
            title = candidate.get("title") or value or raw
            description = candidate.get("description") or ""
            url = candidate.get("url") or search_url
            image = candidate.get("image") or ""
            article = Article(
                barcode=value or raw,
                name=str(title)[:240],
                brand=_guess_brand_simple(str(title), description),
                category="Risultato DuckDuckGo",
                provenance="DuckDuckGo Instant Answer",
                description=_join_non_empty(description, url, separator="\n"),
                image_url=image,
            )
            return LookupResult(True, "DuckDuckGo Instant Answer", article=article, raw_payload={"query": query, "search_url": search_url, "api_response": data})
        except Exception as exc:
            return LookupResult(False, "DuckDuckGo Instant Answer", error=str(exc), raw_payload={"query": query, "search_url": search_url})

    def _lookup_google_web_search(self, parsed: dict[str, str]) -> LookupResult:
        """Build a regular Google Search URL without Custom Search Engine/API usage.

        This provider intentionally does not scrape Google result pages and does not
        call Custom Search JSON API. It is a safe, human-assisted fallback: the
        URL is returned in the lookup diagnostics for operators who need to open
        a browser and inspect results manually. Automated data extraction must use
        the other configured providers.
        """
        raw = parsed.get("raw", "") or parsed.get("value", "")
        value = parsed.get("value", raw)
        template = get_config("provider.google_web.query_template", "{raw} product") or "{raw} product"
        query = template.format(value=value, raw=raw, type=parsed.get("type", ""))
        base_url = get_config("provider.google_web.base_url", "https://www.google.com/search?q={query}") or "https://www.google.com/search?q={query}"
        search_url = base_url.format(query=quote_plus(query), raw=quote_plus(raw), value=quote_plus(value), type=quote_plus(parsed.get("type", "")))
        return LookupResult(
            False,
            "Google Web Search",
            error=tr("Ricerca Google disponibile come link manuale; nessuna Custom Search Engine/API è usata. La ricerca per nome può rilevare EAN/GTIN se abilitata lato applicazione."),
            raw_payload={"query": query, "search_url": search_url},
        )


def _duckduckgo_candidate(data: dict[str, Any]) -> dict[str, str] | None:
    heading = str(data.get("Heading") or "").strip()
    abstract = str(data.get("AbstractText") or data.get("Abstract") or "").strip()
    abstract_url = str(data.get("AbstractURL") or "").strip()
    image = str(data.get("Image") or "").strip()
    if image.startswith("/"):
        image = "https://duckduckgo.com" + image
    if heading and (abstract or abstract_url):
        return {"title": heading, "description": abstract, "url": abstract_url, "image": image}
    for topic in _duckduckgo_topics(data.get("Results") or []) + _duckduckgo_topics(data.get("RelatedTopics") or []):
        text = str(topic.get("Text") or "").strip()
        first_url = str(topic.get("FirstURL") or "").strip()
        icon = topic.get("Icon") or {}
        icon_url = str(icon.get("URL") or "").strip() if isinstance(icon, dict) else ""
        if icon_url.startswith("/"):
            icon_url = "https://duckduckgo.com" + icon_url
        if text and first_url:
            title = text.split(" - ", 1)[0][:240]
            return {"title": title, "description": text, "url": first_url, "image": icon_url}
    return None


def _duckduckgo_topics(items: list[Any]) -> list[dict[str, Any]]:
    collected: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        if "Topics" in item and isinstance(item["Topics"], list):
            collected.extend(_duckduckgo_topics(item["Topics"]))
        else:
            collected.append(item)
    return collected


def _guess_brand_simple(title: str, description: str) -> str:
    text = title or description
    for sep in (" - ", " | ", " – ", ":"):
        if sep in text:
            part = text.split(sep, 1)[0].strip()
            if 1 < len(part) <= 40:
                return part
    words = [w.strip(".,;:()[]") for w in text.split()]
    return words[0][:40] if words else ""


def _enabled(key: str, default: str = "1") -> bool:
    return get_config(key, default) == "1"


def _barcode_lookup_enabled() -> bool:
    return get_config("provider.barcodelookup.enabled", "0") == "1" and bool(get_config("provider.barcodelookup.api_key") or os.getenv("SO_BARCODE_LOOKUP_API_KEY"))


def _binding(row: dict[str, Any], name: str) -> str:
    return str((row.get(name) or {}).get("value") or "").strip()


def _parse_opengtindb_text(text: str) -> dict[str, str]:
    result: dict[str, str] = {}
    if not text:
        return {"error": tr("empty response")}
    lowered = text.lower()
    if "not found" in lowered or "error" in lowered or lowered.startswith("0"):
        result["error"] = text[:200]
        return result
    for line in text.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
        elif ":" in line:
            key, value = line.split(":", 1)
        else:
            continue
        key = key.strip().lower().replace(" ", "_")
        value = value.strip()
        if key and value:
            result[key] = value
    if not result and text:
        result["description"] = text
    return result



def _first_dict(data: dict[str, Any], *names: str) -> dict[str, Any] | list[Any] | None:
    if not isinstance(data, dict):
        return None
    for name in names:
        value = data.get(name)
        if isinstance(value, (dict, list)):
            return value
    return None


def _first(mapping: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = mapping.get(key)
        if isinstance(value, list):
            value = value[0] if value else ""
        if value:
            return str(value).strip()
    return ""


def _join_non_empty(*values: str, separator: str = " ") -> str:
    return separator.join(value for value in values if value)
