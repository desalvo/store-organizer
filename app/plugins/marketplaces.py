"""Opt-in marketplace search links and public product pages for the reader."""
from dataclasses import dataclass
import re
from urllib.parse import quote, urlsplit, urlunsplit

from .base import PluginInfo
from .. import db
from ..code_utils import is_valid_gtin
from ..external_services import LookupResult
from ..i18n import tr


@dataclass(frozen=True)
class Shop:
    name: str
    search: str
    path: str
    aliases: tuple = ()
    images: tuple = ()

    def search_url(self, code):
        return self.search.format(code=quote(code, safe=""))

    def trusted(self, url):
        u = urlsplit(url)
        return (u.scheme == "https" and u.hostname in (urlsplit(self.search).hostname, *self.aliases)
                and u.username is None and u.port in (None, 443) and "\\" not in url and not u.path.startswith("//"))

    def product(self, url):
        u = urlsplit(url)
        if not self.trusted(url) or not re.fullmatch(self.path, u.path, re.I):
            return ""
        return urlunsplit(("https", u.hostname, u.path, "", ""))

    def allow_image(self, url):
        u = urlsplit(url)
        return self.trusted(url) or (u.scheme=="https" and u.hostname in self.images and u.username is None
                                     and u.port in (None,443))


SHOPS = {
    "eprice": Shop("ePRICE", "https://www.eprice.it/search/qs={code}", r"/(?:[^/]+/)*(?:d-\d+|p/\d+)/?",
                   ("eprice.it",), ("images.eprice.it","static.eprice.it")),
    "aliexpress": Shop("AliExpress", "https://it.aliexpress.com/w/wholesale-{code}.html", r"/item/\d+\.html",
                       ("www.aliexpress.com","aliexpress.com"), ("ae01.alicdn.com","ae-pic-a1.aliexpress-media.com")),
    "rs_online": Shop("RS Online", "https://it.rs-online.com/web/c/?searchTerm={code}", r"/web/p/(?:[^/]+/)*[\w-]+/?",
                      images=("media.rs-online.com","docs.rs-online.com")),
    "farnell": Shop("Farnell", "https://it.farnell.com/search?st={code}", r"/(?:[^/]+/)*dp/[\w-]+/?",
                    images=("it.farnell.com","uk.farnell.com","www.farnell.com")),
    "mouser": Shop("Mouser", "https://www.mouser.it/c/?q={code}", r"/(?:en/)?ProductDetail/[^/]+/[^/]+/?",
                   ("www.mouser.com",), ("eu.mouser.com",)),
    "ebay": Shop("eBay", "https://www.ebay.it/sch/i.html?_nkw={code}", r"/itm/(?:[^/]+/)?\d+/?",
                 ("ebay.it","www.ebay.com","ebay.com"), ("i.ebayimg.com",)),
}
DESCRIPTION = "Ricerca nel browser e importazione dal Lettore con verifica del codice."


def is_part_number(code):
    """Only compact product codes. Never reinterpret a failed GTIN check as a PN."""
    return bool(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._+/-]{1,78}[a-zA-Z0-9+]", code)
                and any(ch.isdigit() for ch in code) and ".." not in code and "//" not in code
                and not (code.isdigit() and len(code) in (8, 12, 13, 14)))


class MarketplacePlugin:
    def __init__(self, key):
        self.key = key
        self.shop = SHOPS[key]
        self.info = PluginInfo(key, "lookup", self.shop.name+" · "+DESCRIPTION, enabled=False)

    def enabled(self):
        return db.get_config(f"provider.{self.key}.enabled","0") == "1"

    def supports(self, parsed):
        if parsed["type"] in ("pn", "qr_text"):
            return is_part_number(parsed["value"])
        return parsed["type"]=="barcode" and is_valid_gtin(parsed["value"])

    def lookup(self, parsed):
        # General lookup never performs a background search across retailers.
        return LookupResult(False, self.shop.name, error=tr("Verifica nel browser"),
                            raw_payload={"search_url":self.shop.search_url(parsed["value"])})
