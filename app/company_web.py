"""Read bounded public company pages without credentials, scripts or private network access."""
from html.parser import HTMLParser
from ipaddress import ip_address
import json
import re
import socket
import time
from urllib.parse import urljoin, urlsplit, unquote

import requests
import urllib3

from .profiles import web_link
from .i18n import tr

AGENT = "StoreOrganizer/0.1.20 (https://github.com/desalvo/store-organizer)"
ERRORS = (ValueError, OSError, urllib3.exceptions.HTTPError, requests.RequestException, RecursionError, AssertionError)
PAGE_LIMIT = 1024 * 1024


def fetch(url, limit=PAGE_LIMIT, *, allow=None):
    """Pin each connection to a public address. Keep the original TLS SNI and hostname check."""
    end = time.monotonic() + 9
    for _ in range(4):
        if allow is not None and not allow(url):
            raise ValueError(tr("Destinazione non consentita."))
        parsed = urlsplit(web_link(url))
        host = parsed.hostname
        tls = parsed.scheme == "https"
        port = 443 if tls else 80
        if not host or parsed.port not in (None, port) or "%" in host:
            raise ValueError(tr("È necessario un sito web pubblico su porta standard."))
        host = host.encode("idna").decode("ascii")
        addresses = [ip_address(info[4][0]) for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)]
        if not addresses or any(not ip.is_global or ip.is_multicast or ip.is_reserved for ip in addresses):
            raise ValueError(tr("Sono consentiti solo indirizzi web pubblici."))
        ip = str(min(addresses, key=lambda a: a.version))
        pool = (urllib3.HTTPSConnectionPool(ip, port, server_hostname=host, assert_hostname=host,
                                            cert_reqs="CERT_REQUIRED", ca_certs=requests.certs.where())
                if tls else urllib3.HTTPConnectionPool(ip, port))
        with pool:
            path = parsed.path or "/"
            if parsed.query:
                path += "?" + parsed.query
            if time.monotonic() >= end or path.startswith("//"):
                raise ValueError(tr("Indirizzo o tempi di risposta non validi."))
            with pool.urlopen("GET", path, redirect=False, retries=False, preload_content=False,
                              timeout=urllib3.Timeout(connect=3, read=4, total=max(0.1,end-time.monotonic())),
                              headers={"Host":parsed.netloc.encode("idna").decode("ascii"), "User-Agent":AGENT,
                                       "Accept-Encoding":"identity"}) as response:
                if response.status in (301,302,303,307,308) and response.headers.get("Location"):
                    url = urljoin(url,response.headers["Location"])
                    if tls and urlsplit(url).scheme != "https":
                        raise ValueError(tr("Reindirizzamento non sicuro."))
                    continue
                if response.status != 200:
                    raise ValueError(tr("Sito non disponibile."))
                kind = response.headers.get("Content-Type","").split(";")[0].strip().lower()
                data = bytearray()
                for chunk in response.stream(32768, decode_content=False):
                    if len(data) + len(chunk) > limit or time.monotonic() > end:
                        raise ValueError(tr("Risposta web eccessiva."))
                    data.extend(chunk)
                return url, kind, bytes(data)
    raise ValueError(tr("Troppi reindirizzamenti."))


def scalar(value):
    if isinstance(value, (str,int)):
        return str(value).strip()[:4096]
    if isinstance(value, dict):
        return scalar(value.get("url") or value.get("contentUrl") or value.get("name"))
    if isinstance(value, list) and value:
        return scalar(value[0])
    return ""


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta = {}
        self.organizations = []
        self.structured = False
        self.links = {}

    def handle_starttag(self, tag, attrs):
        a = {k:v or "" for k,v in attrs}
        if tag == "script":
            self.structured = a.get("type","").lower().split(";")[0] == "application/ld+json"
        if tag == "meta" and a.get("content"):
            self.meta[(a.get("property") or a.get("name","")).lower()] = a["content"]
        if tag == "link" and "icon" in a.get("rel","").lower() and a.get("href"):
            self.meta.setdefault("icon",a["href"])
        if tag == "img" and a.get("src") and "logo" in " ".join(a.get(k,"") for k in ("alt","class","id")).lower():
            self.meta.setdefault("logo",a["src"])
        if tag == "a":
            href = a.get("href","")
            for key, prefix in (("email","mailto:"),("phone","tel:")):
                if href.lower().startswith(prefix):
                    self.links.setdefault(key,unquote(href[len(prefix):].split("?")[0]))

    def handle_endtag(self, tag):
        if tag == "script":
            self.structured = False

    def handle_data(self, data):
        if not self.structured:
            return
        try:
            docs = json.loads(data)
        except (ValueError,RecursionError):
            return
        for item in (docs if isinstance(docs,list) else [docs]):
            if not isinstance(item,dict):
                continue
            graph = item.get("@graph",[])
            for node in [item] + (graph if isinstance(graph,list) else []):
                if not isinstance(node,dict):
                    continue
                kind = str(node.get("@type",""))
                if any(t in kind for t in ("Organization","Corporation","LocalBusiness","Manufacturer","Brand","Store")):
                    self.organizations.append(node)


def inspect_site(url):
    source, kind, body = fetch(url)
    if kind not in ("text/html","application/xhtml+xml",""):
        raise ValueError(tr("L’indirizzo deve indicare una pagina web."))
    page = Page()
    page.feed(body.decode("utf-8","replace"))
    page.close()
    meta = page.meta
    entity = next(iter(page.organizations),{})
    def obj(value):
        if isinstance(value,list) and value:
            value = value[0]
        return value if isinstance(value,dict) else {}
    contact = obj(entity.get("contactPoint"))
    address = entity.get("address")
    if not isinstance(address,str):
        address = ", ".join(filter(None,(scalar(obj(address).get(k)) for k in (
            "streetAddress","postalCode","addressLocality","addressRegion","addressCountry"))))
    logo = scalar(entity.get("logo")) or meta.get("logo") or meta.get("og:image") or meta.get("icon")
    profile = dict(website_url=url, source_url=source,
                   name=scalar(entity.get("legalName") or entity.get("name")) or meta.get("og:site_name"),
                   description=scalar(entity.get("description")) or meta.get("description") or meta.get("og:description"),
                   logo_url=web_link(urljoin(source,logo)) if logo else "",
                   tax_id=scalar(entity.get("vatID") or entity.get("taxID")), address=address,
                   contact=scalar(contact.get("name")))
    for field,key in (("email","email"),("phone","telephone")):
        profile[field] = scalar(entity.get(key) or contact.get(key)) or page.links.get(field,"")
    return {k:v.strip()[:4096] for k,v in profile.items() if v and v.strip()}


def wikidata(name):
    """Resolve names to official web links without downloading arbitrary search result pages."""
    def query(**params):
        with requests.get("https://www.wikidata.org/w/api.php", params=dict(format="json", **params),
                          headers={"User-Agent":AGENT}, timeout=(3,5), allow_redirects=False, stream=True) as response:
            response.raise_for_status()
            raw = response.raw.read(2*PAGE_LIMIT+1,decode_content=True)
            if len(raw) > 2*PAGE_LIMIT:
                raise ValueError(tr("Risposta troppo grande."))
            return json.loads(raw)
    hits = query(action="wbsearchentities", search=name, language="it", uselang="it", limit=5).get("search", [])
    ids = [row["id"] for row in hits if re.fullmatch(r"Q\d+",row.get("id",""))]
    if not ids:
        return []
    docs = query(action="wbgetentities", ids="|".join(ids), props="claims").get("entities",{})
    results = []
    for hit in hits:
        claims = docs.get(hit["id"],{}).get("claims",{})
        def values(prop):
            return [scalar(c.get("mainsnak",{}).get("datavalue",{}).get("value")) for c in claims.get(prop,[])
                    if c.get("rank") != "deprecated"]
        website = next((web_link(v) for v in values("P856") if web_link(v)), "")
        if website:
            results.append(dict(title=hit.get("label",name), description=hit.get("description",""), url=website))
    return results
