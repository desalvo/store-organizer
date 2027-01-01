"""Read a single selected public catalogue. Only verified matches can skip review."""
from dataclasses import asdict
from datetime import datetime, timezone
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit

from . import amazon_share, company_web, shared_products
from .code_utils import is_valid_gtin
from .plugins.equipment import amazon_url, same_code
from .plugins.marketplaces import SHOPS
from .plugins.registry import removed

ITALY = {"www.amazon.it","amazon.it","m.amazon.it","smile.amazon.it"}
AMAZON = "https://www.amazon.it/dp/"


def active(manager):
    missing = removed()
    return {p.info.name:p for p in manager.lookup_plugins
            if (p.info.name in SHOPS or p.info.name in ("amazon_it","amazon_sp","keepa"))
            and p.info.name not in missing and p.enabled()}


def identifier(code, key):
    if (re.fullmatch(r"[0-9]{8}|[0-9]{12,14}", code) and len(set(code)) > 1 and is_valid_gtin(code)):
        return dict(type="barcode",value=code)
    if key=="amazon":
        if re.fullmatch("B[A-Z0-9]{9}", code, re.I):
            return dict(type="asin",value=code.upper())
        if re.fullmatch(r"https://\S+",code,re.I) and urlsplit(code).hostname in ITALY:
            _, asin = amazon_share.shared_link(code)
            if asin:
                return dict(type="asin",value=asin)
    raise ValueError


def amazon_allowed(url):
    return urlsplit(url).hostname in ITALY | amazon_share.SHORT and amazon_share.allowed(url)


def product_link(key, url):
    if key != "amazon":
        return SHOPS[key].product(url)
    clean, asin = amazon_share.shared_link(url)
    return (AMAZON+asin if asin else clean) if clean and amazon_allowed(clean) else ""


class Results(HTMLParser):
    def __init__(self, key, base):
        super().__init__()
        self.key, self.base, self.links = key, base, {}
        self.card = self.anchor = self.title = ""
        self.depth = 0
        self.labelled = False

    def handle_starttag(self, tag, attrs):
        a = {k:v or "" for k,v in attrs}
        if self.key=="amazon":
            if tag=="div":
                if self.depth:
                    self.depth += 1
                elif (a.get("data-component-type")=="s-search-result"
                      and re.fullmatch("[A-Z0-9]{10}",a.get("data-asin",""))
                      and not re.search("sponsored|adholder",a.get("class",""),re.I)):
                    self.card, self.depth = AMAZON+a["data-asin"], 1
            if self.card and tag=="h2":
                self.anchor, self.title = self.card, a.get("aria-label","")
                self.labelled = bool(self.title)
        elif tag=="a" and a.get("href"):
            try:
                self.anchor = product_link(self.key,urljoin(self.base,a["href"]))
            except ValueError:
                self.anchor = ""
            self.title = a.get("title","") or a.get("aria-label","")
        if self.anchor and tag=="img" and not self.title:
            self.title = a.get("alt","")

    def handle_data(self, data):
        if self.anchor and not self.labelled and len(self.title)<300:
            self.title += data

    def handle_endtag(self, tag):
        if self.depth and tag=="div":
            self.depth -= 1
            if not self.depth:
                self.card = ""
        if self.anchor and tag==("h2" if self.key=="amazon" else "a"):
            title = " ".join(self.title.split())[:220]
            if title and len(self.links)<8:
                self.links.setdefault(self.anchor,title)
            self.anchor = self.title = ""


def search(key, url):
    def allowed(link):
        u = urlsplit(link)
        if key=="amazon":
            return (u.hostname in ITALY and u.scheme=="https" and u.username is None
                    and u.port in (None,443) and (u.path in ("/s","/s/") or amazon_allowed(link)))
        return SHOPS[key].trusted(link)
    final, kind, body = company_web.fetch(url,5*1024*1024,allow=allowed)
    if not allowed(final) or kind not in ("text/html","application/xhtml+xml",""):
        raise ValueError
    html = body.decode("utf-8","replace")
    if re.search(r"robot check|<title>[^<]*(?:captcha|access denied)|/errors/validateCaptcha",html[:18000],re.I):
        raise ValueError
    direct = product_link(key,final)
    if direct:
        return {direct:""}
    parser = Results(key,final)
    parser.feed(html)
    parser.close()
    return parser.links


def lookup(providers, key, parsed, link, confirmed):
    """Return a product or a set of links to review. Never fetch the whole result list."""
    code = parsed["value"]
    by_asin = parsed["type"]=="asin"
    if key=="amazon":
        if not link:
            for name in ("amazon_sp","keepa"):
                if name in providers:
                    result = providers[name].lookup(parsed)
                    if result.found and result.article:
                        asin = result.raw_payload["asin"]
                        data = asdict(result.article)
                        data.update(barcode=asin,source=result.source,ids={"ASIN":asin},offer={},
                                    observed=datetime.now(timezone.utc).isoformat(timespec="minutes"),
                                    pictures=[data.pop("image_url")],final_url=AMAZON+asin)
                        return data, {}
        if "amazon_it" not in providers:
            raise ValueError
    if link:
        url = product_link(key,link)
    elif by_asin:
        url = AMAZON+code
    else:
        results = search(key,search_url(key,parsed))
        if len(results)!=1:
            return None,results
        url = next(iter(results))
    if not url:
        raise ValueError
    allow = amazon_allowed if key=="amazon" else SHOPS[key].product
    data = shared_products.get_page(url, allow=allow)
    canonical = product_link(key,data["final_url"])
    if not canonical or (by_asin and data["barcode"]!=code):
        raise ValueError
    evidence = data.pop("product_codes")
    if not by_asin and evidence and not all(same_code(code,v) for v in evidence):
        return None,None
    if not by_asin and not evidence and not (confirmed and link==canonical):
        return None,{canonical:data["name"]}
    data["final_url"] = canonical
    data["source"] = "Amazon.it" if key=="amazon" else SHOPS[key].name
    if key != "amazon":
        data["barcode"] = code
    return data,{}


def search_url(key, parsed):
    return amazon_url(parsed) if key=="amazon" else SHOPS[key].search_url(parsed["value"])


def image(key, data):
    allowed = amazon_share.media_url if key=="amazon" else SHOPS[key].allow_image
    for url in data["pictures"]:
        if url and allowed(url):
            return shared_products.photo(url,allow=allowed)
    return None
