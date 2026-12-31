"""Opt-in catalogues. Only a validated GTIN is eligible for a remote request."""
import requests

from app.catalog import Article
from app.code_utils import is_valid_gtin
from app.company_web import AGENT
from app.db import get_config
from app.external_services import LookupResult
from app.profiles import web_link
from .base import PluginInfo


CATALOGUES = {
    "openlibrary": ("Open Library", "Libri e manuali con ISBN-13. Titolo, editore, autori e copertina."),
    "openproductsfacts": ("Open Products Facts", "Prodotti non alimentari. API sperimentale."),
    "openbeautyfacts": ("Open Beauty Facts", "Cosmetici e cura della persona. API sperimentale."),
    "openpetfoodfacts": ("Open Pet Food Facts", "Alimenti per animali. API sperimentale."),
    "goupc_api": ("Go-UPC API", "Catalogo generalista automatico. Ogni richiesta può consumare credito."),
}
LINKS = {key:f"https://world.{key}.org/product/{{barcode}}" for key in CATALOGUES if key.endswith("facts")}
LINKS.update(openlibrary="https://openlibrary.org/isbn/{barcode}", goupc_api="https://go-upc.com/barcode/{barcode}")


def text(row, *fields):
    for field in fields:
        value = row.get(field)
        if isinstance(value,str) and value.strip():
            return value.strip()[:4096]
    return ""


def names(items):
    return ", ".join(text(item,"name") for item in (items or []) if isinstance(item,dict))


class ProductCodePlugin:
    def __init__(self, service, key):
        self.service = service
        self.key = key
        self.source, description = CATALOGUES[key]
        self.info = PluginInfo(key, "lookup", self.source + " · " + description, enabled=False)

    def enabled(self):
        return get_config(f"provider.{self.key}.enabled","0") == "1"

    def supports(self, parsed):
        code = parsed.get("value","")
        if parsed.get("type")!="barcode" or not code.isdigit() or not is_valid_gtin(code):
            return False
        return self.key!="openlibrary" or (len(code.lstrip("0"))==13 and code.lstrip("0").startswith(("978","979")))

    def lookup(self, parsed):
        def miss(reason):
            return LookupResult(False, self.source, error=reason)
        if not self.supports(parsed):
            return miss("Formato non supportato.")
        code = parsed["value"]
        query = code[1:] if len(code)==14 and code.startswith("0") else code
        headers = {"User-Agent":AGENT}
        params = {}
        if self.key=="openlibrary":
            url = "https://openlibrary.org/api/books"
            params = dict(bibkeys="ISBN:"+query,format="json",jscmd="data")
        elif self.key=="goupc_api":
            key = get_config("provider.goupc_api.api_key","").strip()
            if not key:
                return miss("Chiave API mancante.")
            headers["Authorization"] = "Bearer " + key
            url = "https://go-upc.com/api/v1/code/" + query
        else:
            url = f"https://world.{self.key}.org/api/v3/product/{query}.json"
            params["fields"] = ("code,product_name_it,product_name,product_name_en,brands,categories,"
                                "generic_name_it,generic_name,quantity,image_front_url,image_url")
        try:
            response = self.service.session.get(url, params=params, headers=headers,
                                                timeout=self.service.timeout, allow_redirects=False)
            if response.status_code!=200:
                return miss("Nessuna scheda disponibile (HTTP " + str(response.status_code) + ").")
            record = response.json()
            if self.key=="openlibrary":
                book = record.get("ISBN:"+query) or {}
                title, brand = text(book,"title"), names(book.get("publishers"))
                image = text(book.get("cover") or {},"large","medium","small")
                description = " · ".join(filter(None,[text(book,"subtitle"),names(book.get("authors")),text(book,"publish_date")]))
                category = "Libri"
            else:
                product = record.get("product") or {}
                returned = str(record.get("code") or product.get("code") or "")
                if not returned.isdigit() or returned.zfill(14)!=code.zfill(14):
                    return miss("Risposta senza codice corrispondente.")
                if self.key=="goupc_api":
                    title, brand = text(product,"name"), text(product,"brand")
                    image = text(product,"imageUrl")
                    description, category = text(product,"description"), text(product,"category")
                else:
                    title, brand = text(product,"product_name_it","product_name","product_name_en"), text(product,"brands")
                    image = text(product,"image_front_url","image_url")
                    description = " · ".join(filter(None,[text(product,"generic_name_it","generic_name"), text(product,"quantity")]))
                    category = text(product,"categories").split(",")[-1].strip()
            if not title:
                return miss("Articolo non trovato.")
            article = Article(code,title,brand=brand,description=description,category=category,
                              image_url=web_link(image),provenance=self.source)
            return LookupResult(True,self.source,article,raw_payload={"search_url":LINKS[self.key].format(barcode=query)})
        except (requests.RequestException, ValueError, TypeError, AttributeError, RecursionError):
            return miss("Servizio non disponibile o risposta non valida.")
