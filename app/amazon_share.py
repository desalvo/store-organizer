"""Import a single public product page explicitly shared by the operator. No search or session."""
from html.parser import HTMLParser
import json
import re
from urllib.parse import urlsplit, urlunsplit

from . import company_web
from .catalog import Article
from .profiles import web_link
from .i18n import tr

SHORT = {"amzn.eu","amzn.to","a.co"}
STORES = {"amazon.it","amazon.com","amazon.fr","amazon.de","amazon.co.uk","amazon.es"}
PAGES = {prefix+domain for domain in STORES for prefix in ("","www.","m.","smile.")}
ASIN = re.compile(r"/(?:dp|gp/product|gp/aw/d|product)/([A-Z0-9]{10})(?:/|$)",re.I)


def shared_link(value):
    for match in re.finditer(r"https://[^\s<>\"']+",value[:4096],re.I):
        try:
            u = urlsplit(match.group().rstrip(".,;:!?)】]"))
            if u.username is not None or u.port not in (None,443) or "\\" in u.netloc:
                continue
            if u.hostname in SHORT and re.fullmatch(r"/(?:[A-Za-z0-9_-]+/){0,2}[A-Za-z0-9_-]{3,100}/?",u.path):
                return urlunsplit(("https",u.hostname,u.path,"","")), ""
            if u.hostname in PAGES and (item := ASIN.search(u.path)):
                code = item.group(1).upper()
                return "https://"+u.hostname+"/dp/"+code, code
        except ValueError:
            continue
    return "", ""


def allowed(url):
    clean, _ = shared_link(url)
    return bool(clean) and urlsplit(url).hostname == urlsplit(clean).hostname and urlsplit(url).scheme=="https"


class ProductPage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.values = {}
        self.reading = self.depth = self.jsonld = None
        self.schema = {}
        self.products = []
        self.images = []
        self.props = {}
        self.cells = []
        self.rows = {}
        self.price_area = 0

    def handle_starttag(self, tag, attrs):
        a = {k:v or "" for k,v in attrs}
        key = a.get("id","")
        if tag=="meta":
            tagname = a.get("property") or a.get("name")
            self.values[tagname] = a.get("content","")
            if tagname in ("og:image","og:image:url","twitter:image"):
                self.images.append(a.get("content",""))
        if a.get("itemprop"):
            value = a.get("content") or a.get("src") or a.get("href")
            if value:
                self.props.setdefault(a["itemprop"],value)
        if tag=="script" and a.get("type","").lower()=="application/ld+json":
            self.jsonld = True
        if key in ("corePrice_feature_div","corePriceDisplay_desktop_feature_div","apex_desktop","corePrice_mobile_feature_div"):
            self.price_area = 1
        elif self.price_area and tag=="div":
            self.price_area += 1
        if self.price_area and "a-offscreen" in a.get("class","").split() and not self.values.get("price"):
            key = "price"
        if key in ("productTitle","bylineInfo","price","priceblock_ourprice","sellerProfileTriggerId","availability") and tag in ("span","a","h1","div"):
            self.reading = key
            self.depth = tag
        if key in ("landingImage","imgBlkFront") and tag=="img":
            self.values["image"] = a.get("data-old-hires") or a.get("src","")
        if key=="ASIN" and tag=="input":
            self.values["asin"] = a.get("value","")
        if tag=="tr":
            self.cells = []
        if tag in ("td","th"):
            self.cells.append("")

    def handle_data(self,data):
        if self.jsonld:
            try:
                payload = json.loads(data)
            except (ValueError,RecursionError):
                return
            for node in payload if isinstance(payload,list) else [payload]:
                if not isinstance(node,dict):
                    continue
                graph = node.get("@graph",[])
                for item in [node]+(graph if isinstance(graph,list) else []):
                    if isinstance(item,dict):
                        types = item.get("@type")
                        if types in ("Product","https://schema.org/Product") or (isinstance(types,list) and "Product" in types):
                            self.products.append(item)
                            if not self.schema:
                                self.schema = item
            return
        if self.reading:
            self.values[self.reading] = (self.values.get(self.reading,"")+data)[:1024]
        if self.cells and len(self.cells)<=2:
            self.cells[-1] = (self.cells[-1]+data)[:400]

    def handle_endtag(self,tag):
        if tag=="script":
            self.jsonld = False
        if self.price_area and tag=="div":
            self.price_area -= 1
        if tag==self.depth:
            self.reading = None
        if tag=="tr" and len(self.cells)==2:
            key,value = [" ".join(s.replace("\u200e","").split()) for s in self.cells]
            self.rows[key.lower().rstrip(":")] = value
            self.cells = []


def product(url, expected, html, parser=None):
    if re.search(r"captcha|robot check|automated access to amazon data",html[:18000],re.I):
        raise ValueError(tr("Verifica richiesta da Amazon."))
    if parser is None:
        parser = ProductPage()
        parser.feed(html)
        parser.close()
    fields, schema, rows = parser.values, parser.schema, parser.rows
    clean, asin = shared_link(url)
    if not asin or (expected and asin!=expected) or (fields.get("asin") and fields["asin"]!=asin):
        raise ValueError(tr("Prodotto diverso da quello condiviso."))
    title = fields.get("productTitle","").strip() or company_web.scalar(schema.get("name")) or fields.get("og:title","")
    if not title or re.search(r"^(amazon(\.\w+)?(\s*[:|.-]\s*)?(captcha|sign.in|accedi|login)?|robot check)$",title.strip(),re.I):
        raise ValueError(tr("Scheda prodotto non disponibile."))
    def detail(*keys):
        return next((rows[k] for k in keys if rows.get(k)), "")
    brand = company_web.scalar(schema.get("brand")) or detail("marchio","marca","brand","produttore","manufacturer")
    if not brand:
        line = fields.get("bylineInfo","").strip()
        match = re.fullmatch(r"(?:visita lo store di |marca:\s*|brand:\s*|visit the )(.+?)(?: store)?",line,re.I)
        brand = match.group(1) if match else ""
    model = company_web.scalar(schema.get("model")) or detail("numero modello articolo","item model number","modello","nome modello","model name")
    picture = web_link(fields.get("image") or company_web.scalar(schema.get("image")) or fields.get("og:image"))
    if picture and not media_url(picture):
        picture = ""
    summary = company_web.scalar(schema.get("description")) or fields.get("og:description","")
    info = "\n".join(filter(None,[model,"ASIN "+asin,summary[:2048] if summary!=title else "",clean]))
    return Article(asin," ".join(title.split())[:300],brand=brand[:200],category=company_web.scalar(schema.get("category")),
                   description=info,image_url=picture,provenance="Link Amazon")


def media_url(url):
    parsed = urlsplit(url)
    return (parsed.scheme=="https" and parsed.hostname in {"m.media-amazon.com","images-na.ssl-images-amazon.com",
            "images-eu.ssl-images-amazon.com","images.amazon.com"} and parsed.username is None and parsed.port in (None,443))
