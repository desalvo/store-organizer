"""Preview one public product supplied by the user. Never follow links embedded in a QR automatically."""
import base64
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import datetime, timezone
import re
from urllib.parse import urljoin, urlsplit

from . import amazon_share, company_web, labels
from .code_utils import is_valid_gtin
from .company_web import scalar
from .profiles import web_link
from .i18n import tr


def first_link(value):
    match = re.search(r"https?://[^\s<>\"']+",value[:4096],re.I)
    return web_link(match.group().rstrip(".,;:!?)】]")) if match else ""


def get_page(link, *, allow=None):
    url, expected = amazon_share.shared_link(link)
    if not url and urlsplit(link).hostname in amazon_share.PAGES | amazon_share.SHORT:
        raise ValueError(tr("Condividi una scheda, non una ricerca."))
    final, kind, body = company_web.fetch(url or link,6*1024*1024,allow=allow or (amazon_share.allowed if url else None))
    if kind not in ("text/html","application/xhtml+xml",""):
        raise ValueError
    html = body.decode("utf-8","replace")
    page = amazon_share.ProductPage()
    page.feed(html)
    page.close()
    if allow and (not allow(final) or len(page.products)>1):
        raise ValueError
    if url or urlsplit(final).hostname in amazon_share.PAGES:
        article = amazon_share.product(final,expected,html,page)
        data = asdict(article)
        data["ids"] = {"ASIN":article.barcode}
    else:
        data = extract(page,final)
    if allow:
        if url and page.schema.get("asin") and page.schema["asin"] != article.barcode:
            raise ValueError
        data["part_numbers"] = part_numbers(page)
        data["product_codes"] = product_codes(page)
    offer_summary(page,data)
    data.update(shared_url=url or link,final_url=amazon_share.shared_link(final)[0] or final,observed=datetime.now(timezone.utc).isoformat(timespec="minutes"))
    paths = [data.pop("image_url","")]
    pictures = page.schema.get("image",[])
    for pic in (pictures if isinstance(pictures,list) else [pictures]):
        paths.append(scalar(pic))
    paths.extend([page.props.get("image"), *page.images])
    data["pictures"] = list(dict.fromkeys(web_link(urljoin(final,p)) for p in paths if p))
    data["pictures"] = [url for url in data["pictures"] if url][:5]
    return data


def extract(page,final):
    if len(page.products)>1:
        raise ValueError(tr("Pagina con più prodotti."))
    p, meta, props = page.schema, page.values, page.props
    def read(key,*extra):
        return scalar(p.get(key)) or props.get(key,"") or next((meta[k] for k in extra if meta.get(k)), "")
    gtin = next((read(k) for k in ("gtin","gtin13","gtin14","gtin12","gtin8")
                 if read(k).isdigit() and is_valid_gtin(read(k))), "")
    ids = {"GTIN":gtin,"MPN":read("mpn","product:mpn"),"SKU":read("sku","product:retailer_item_id"),
           "Modello":read("model"),"ID":read("productID")}
    ids = {k:v[:140] for k,v in ids.items() if v}
    code = next(iter(ids.values()),"")
    title = read("name","og:title","twitter:title")
    price = read("price","product:price:amount","og:price:amount")
    if not title or not (p or ids or price or "product" in meta.get("og:type","").lower() or page.images):
        raise ValueError(tr("Scheda non disponibile."))
    brand = p.get("brand") or p.get("manufacturer") or {}
    if isinstance(brand,list):
        brand = next(iter(brand),{})
    if isinstance(brand,dict):
        brand = brand.get("name")
    details = [read("description","og:description","description","twitter:description")]
    for item in (p.get("additionalProperty") or [])[:25] if isinstance(p.get("additionalProperty"),list) else []:
        if isinstance(item,dict) and item.get("name") and item.get("value"):
            details.append(scalar(item["name"])+" · "+scalar(item["value"]))
    return dict(name=title[:300], barcode=code, ids=ids, brand=scalar(brand) or read("brand","product:brand"),
                description="\n".join(filter(None,details))[:8000], category=read("category","product:category"),
                provenance=urlsplit(final).hostname)


def offer_summary(page,data):
    p, meta, props = page.schema, page.values, page.props
    offers = p.get("offers") or {}
    if isinstance(offers,list):
        offers = offers[0] if len(offers)==1 else {}
    if not isinstance(offers,dict):
        offers = {}
    def read(key,*extra):
        value = offers.get(key,props.get(key))
        if isinstance(value,dict):
            value = value.get("name")
        return str(value).strip() if isinstance(value,(str,int,float)) else next(
            (meta[k].strip() for k in extra if meta.get(k)),"")
    raw = read("price","product:price:amount","og:price:amount","price","priceblock_ourprice")
    currency = read("priceCurrency","product:price:currency","og:price:currency").upper()
    if not currency:
        currency = next((v for k,v in (("€","EUR"),("£","GBP"),("$","USD")) if k in raw),"")
    amount = re.sub(r"[€£$\s]|EUR|USD|GBP","",raw,flags=re.I)
    if "," in amount and "." in amount:
        amount = amount.replace("." if amount.rfind(",")>amount.rfind(".") else ",","")
    price = amount.replace(",",".") if re.fullmatch(r"\d{1,10}([.,]\d{1,4})?",amount) else ""
    if not re.fullmatch("[A-Z]{3}",currency):
        currency = ""
    extras = {"Venditore":read("seller","sellerProfileTriggerId"),"Disponibilità":read("availability","product:availability","availability").split("/")[-1],
              "Condizione":read("itemCondition","product:condition").split("/")[-1],
              "Prezzo valido fino al":read("priceValidUntil"), "Prezzo osservato":" ".join(filter(None,[price,currency])) if price else raw,
              "Prezzo minimo":read("lowPrice"),"Prezzo massimo":read("highPrice"),"Valuta":currency}
    data.update(price=price if currency else "",currency=currency,
                offer={k:v[:256] for k,v in extras.items() if v})


def photo(url, thumbnail=False, *, allow=None):
    import cv2
    try:
        _, kind, data = company_web.fetch(url,labels.MAX_BYTES,**({"allow":allow} if allow else {}))
        if not kind.startswith("image/"):
            return None
        image = labels._resize(labels._decode(data), 240 if thumbnail else 2200)
        ok, jpg = cv2.imencode(".jpg",image,[cv2.IMWRITE_JPEG_QUALITY,90])
        if ok and jpg.size<=labels.MAX_BYTES:
            return jpg.tobytes()
    except (*company_web.ERRORS,cv2.error):
        return None


def preview(data):
    with ThreadPoolExecutor(max_workers=5) as pool:
        pictures = data.pop("pictures")
        images = pool.map(lambda url:photo(url,True),pictures)
        data["photos"] = [dict(url=url, preview="data:image/jpeg;base64,"+base64.b64encode(img).decode("ascii"))
                          for url,img in zip(pictures,images) if img]
    return data


def part_numbers(page):
    """Treat conflicting labelled fields as a mismatch, even across different formats."""
    values = set()
    for fields in (page.schema, page.props, page.rows, page.values):
        for key, raw in fields.items():
            if not key or key.casefold() not in ("mpn", "product:mpn", "manufacturer part number",
                                                 "codice produttore", "codice del produttore"):
                continue
            for value in raw if isinstance(raw, list) else [raw]:
                if text := scalar(value).strip():
                    values.add(text)
    return values


def product_codes(page):
    """Read only labelled product fields. Text in search results or reviews is not evidence."""
    values = set()
    for fields in (page.schema, page.props, page.rows):
        for key, raw in fields.items():
            if not re.fullmatch(r"(?:gtin|ean|upc|isbn|codice a barre)(?:[- ]?(?:8|12|13|14))?",key,re.I):
                continue
            for value in raw if isinstance(raw,list) else [raw]:
                for part in re.split("[,;/]",scalar(value)):
                    token = re.sub(r"[\s\u200e\u200f-]", "",part)
                    if re.fullmatch(r"[0-9]{8}|[0-9]{12,14}",token):
                        values.add(token)
    return sorted(values)
