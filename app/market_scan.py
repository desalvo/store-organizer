"""Read a single selected public catalogue. Only verified matches can skip review."""
from dataclasses import asdict
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
import re
from urllib.parse import urljoin, urlsplit

from . import amazon_share, company_web, shared_products
from .catalog import normalize_barcode
from .code_utils import is_valid_gtin
from .plugins.equipment import amazon_url, same_code
from .plugins.marketplaces import SHOPS, is_part_number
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
    if is_part_number(code):
        return dict(type="pn", value=code)
    raise ValueError


def amazon_allowed(url):
    return urlsplit(url).hostname in ITALY | amazon_share.SHORT and amazon_share.allowed(url)


def product_link(key, url):
    if key != "amazon":
        return SHOPS[key].product(url)
    clean, asin = amazon_share.shared_link(url)
    return (AMAZON+asin if asin else clean) if clean and amazon_allowed(clean) else ""


class Results(HTMLParser):
    def __init__(self, key, base, part=""):
        super().__init__()
        self.key, self.base, self.links = key, base, {}
        self.card = self.anchor = self.title = ""
        self.depth = 0
        self.labelled = False
        self.part = part.casefold()
        self.listing = False

    def add(self, url, title):
        title = " ".join(title.split())[:220]
        if not title or not url:
            return
        if self.part and self.part in title.casefold():
            # A matching title can occur below promoted results, or after an image link.
            if url not in self.links and len(self.links) == 8:
                for other in reversed(self.links):
                    if self.part not in self.links[other].casefold():
                        del self.links[other]
                        break
            if len(self.links) < 8 or url in self.links:
                self.links[url] = title
        elif len(self.links) < 8:
            self.links.setdefault(url, title)

    def structured_results(self, data):
        """Some catalogues expose only a schema.org ItemList before JavaScript runs."""
        if len(data) > 1024 * 1024:
            return
        try:
            payload = json.loads(data)
        except (ValueError, RecursionError):
            return
        nodes = payload if isinstance(payload, list) else [payload]
        for node in nodes:
            if not isinstance(node, dict):
                continue
            graph = node.get("@graph", [])
            for listing in [node] + (graph if isinstance(graph, list) else []):
                if not isinstance(listing, dict) or listing.get("@type") not in ("ItemList", "https://schema.org/ItemList"):
                    continue
                entries = listing.get("itemListElement")
                if not isinstance(entries, list):
                    continue
                for entry in entries[:100]:
                    if not isinstance(entry, dict):
                        continue
                    item = entry.get("item", entry)
                    if not isinstance(item, dict):
                        continue
                    url = item.get("url") or entry.get("url")
                    title = item.get("name") or entry.get("name")
                    if isinstance(url, str) and isinstance(title, str):
                        try:
                            self.add(product_link(self.key, urljoin(self.base, url)), title)
                        except ValueError:
                            continue

    def handle_starttag(self, tag, attrs):
        a = {k:v or "" for k,v in attrs}
        if tag == "script":
            self.listing = self.part and a.get("type","").lower() == "application/ld+json"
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
        if self.listing:
            self.structured_results(data)
        elif self.anchor and not self.labelled and len(self.title)<300:
            self.title += data

    def handle_endtag(self, tag):
        if tag == "script":
            self.listing = False
        if self.depth and tag=="div":
            self.depth -= 1
            if not self.depth:
                self.card = ""
        if self.anchor and tag==("h2" if self.key=="amazon" else "a"):
            self.add(self.anchor, self.title)
            self.anchor = self.title = ""


def search(key, url, part=""):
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
    parser = Results(key,final,part)
    parser.feed(html)
    parser.close()
    return parser.links


def lookup(providers, key, parsed, link, confirmed):
    """Return a product or a set of links to review. Never fetch the whole result list."""
    code = parsed["value"]
    by_asin = parsed["type"]=="asin"
    by_pn = parsed["type"] == "pn"
    if key=="amazon":
        if not link and not by_pn:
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
        results = search(key,search_url(key,parsed),code if by_pn else "")
        if by_pn and any(results.values()):
            # Always present even a single candidate before loading and importing it.
            return None, dict(sorted(results.items(), key=lambda pair: code.casefold() not in pair[1].casefold()))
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
    declared = data.pop("part_numbers")
    if by_pn:
        if any(value.casefold() != code.casefold() for value in declared):
            return None, None
        if not (confirmed and link == canonical):
            return None, {canonical:data["name"]}
        # GTIN identifies the package, MPN the part. Keep both when available.
        if len(evidence) == 1 and is_valid_gtin(evidence[0]) and len(set(evidence[0])) > 1:
            data["ids"]["GTIN"] = evidence[0]
        elif evidence:
            data["ids"].pop("GTIN", None)
        data["ids"]["MPN"] = code
    elif not by_asin:
        if evidence and not all(same_code(code,v) for v in evidence):
            return None,None
        if not evidence and not (confirmed and link==canonical):
            return None,{canonical:data["name"]}
    data["final_url"] = canonical
    data["source"] = "Amazon.it" if key=="amazon" else SHOPS[key].name
    if key != "amazon":
        data["barcode"] = (data["ids"].get("GTIN") or normalize_barcode(code)) if by_pn else code
    return data,{}


def search_url(key, parsed):
    return amazon_url(parsed) if key=="amazon" else SHOPS[key].search_url(parsed["value"])


def image(key, data):
    allowed = amazon_share.media_url if key=="amazon" else SHOPS[key].allow_image
    for url in data["pictures"]:
        if url and allowed(url):
            return shared_products.photo(url,allow=allowed)
    return None
