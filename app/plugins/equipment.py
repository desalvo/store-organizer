"""Opt-in adapters for the IT catalogue and the Italian marketplace."""
from datetime import datetime, timezone
import re
from urllib.parse import quote_plus

import requests

from app.catalog import Article
from app.code_utils import is_valid_gtin
from app.db import get_config
from app.external_services import LookupResult
from app.profiles import web_link
from .base import PluginInfo
from .product_codes import text
from ..i18n import tr

MARKET = "APJ6JRA9NG5V4"
EQUIPMENT = {
    "icecat": ("Icecat", "Informatica, elettronica e apparecchiature. GTIN oppure marca e codice produttore."),
    "amazon_sp": ("Amazon.it SP-API", "Catalog Items API per venditori e fornitori autorizzati. Richiede il ruolo Product Listing."),
    "keepa": ("Keepa · Amazon.it", "Import automatico per ASIN o GTIN. Richiede un piano API Keepa a consumo di token."),
    "amazon_it": ("Amazon.it", "Solo link di ricerca nel browser. Nessuna chiamata automatica al marketplace."),
}
SETTINGS = {
    "icecat": [("username","Utente Open Icecat",False), ("token","API token Full Icecat (alternativo)",True)],
    "amazon_sp": [("client_id","Client ID LWA",True), ("client_secret","Client secret LWA",True),
                  ("refresh_token","Refresh token del partner",True)],
    "keepa": [("api_key","Chiave API Keepa",True)],
    "amazon_it": [],
}


def amazon_url(parsed):
    if parsed["type"]=="asin":
        return "https://www.amazon.it/dp/"+parsed["value"]
    return "https://www.amazon.it/s?k="+quote_plus(parsed["value"])


def same_code(code, value):
    return str(value).isdigit() and str(value).zfill(14)==code.zfill(14)


def description(*values):
    return "\n".join(dict.fromkeys(v for v in values if v))


class EquipmentPlugin:
    def __init__(self, service, key):
        self.service, self.key = service, key
        self.source, details = EQUIPMENT[key]
        self.info = PluginInfo(key,"lookup",self.source+" · "+details,enabled=False)

    def option(self, key):
        return get_config(f"provider.{self.key}.{key}","").strip()

    def enabled(self):
        return self.option("enabled")=="1"

    def supports(self, parsed):
        if parsed["type"]=="asin":
            return self.key!="icecat" and bool(re.fullmatch("[A-Z0-9]{10}",parsed["value"]))
        if self.key=="amazon_it":
            return parsed["type"] in ("barcode","qr_text") and len(parsed["value"])<=160
        return parsed["type"]=="barcode" and parsed["value"].isdigit() and is_valid_gtin(parsed["value"])

    def request(self, url, params, headers=None):
        response = self.service.session.get(url, params=params, headers=headers or {},
                                            allow_redirects=False, timeout=self.service.timeout)
        if response.status_code!=200:
            raise ValueError
        return response.json()

    def lookup(self, parsed):
        if not self.supports(parsed):
            return LookupResult(False,self.source,error=tr("Codice non supportato."))
        if self.key=="amazon_it":
            return LookupResult(False,self.source,error=tr("Verifica nel browser"),
                                raw_payload={"search_url":amazon_url(parsed)})
        if not any(self.option(k) for k,_,_ in SETTINGS[self.key]):
            return LookupResult(False,self.source,error=tr("Configurazione mancante."))
        code = parsed["value"]
        try:
            if self.key=="icecat":
                return self.icecat(code)
            if self.key=="amazon_sp":
                return self.seller(code,parsed["type"]=="asin")
            return self.keepa(code,parsed["type"]=="asin")
        except (requests.RequestException,ValueError,TypeError,KeyError,AttributeError,IndexError,RecursionError):
            # Neither provider bodies nor exception messages (which can include keys) leave this adapter.
            return LookupResult(False,self.source,error=tr("Nessuna scheda univoca o provider non disponibile."))

    def icecat(self, code, brand=""):
        params = dict(lang="IT",content="generalinfo,image")
        if brand:
            params.update(Brand=brand,ProductCode=code)
        else:
            params.update(GTIN=code)
        headers = {}
        if self.option("token"):
            headers["api-token"] = self.option("token")
        elif self.option("username"):
            params["shopname"] = self.option("username")
        else:
            raise ValueError
        data = self.request("https://live.icecat.biz/api",params,headers)["data"]
        info = data["GeneralInfo"]
        if brand:
            if (text(info,"Brand").casefold()!=brand.casefold()
                    or text(info,"BrandPartCode").casefold()!=code.casefold()):
                raise ValueError
        elif not any(same_code(code,v) for v in info.get("GTIN",[])):
            raise ValueError
        title = text(info,"Title","ProductName")
        if not title:
            raise ValueError
        specs = info.get("Description") or {}
        category = text((info.get("Category") or {}).get("Name") or {},"Value")
        article = Article(code,title,brand=text(info,"Brand"),category=category,provenance=self.source,
                          image_url=web_link(text(data.get("Image") or {},"HighPic","Pic500x500","LowPic")),
                          description=description(text(info,"ProductName"),text(info,"BrandPartCode"),
                                                  text(specs,"LongProductName","MiddleDesc"),web_link(text(specs,"URL"))))
        return LookupResult(True,self.source,article)

    def seller(self, code, asin):
        auth = {key:self.option(key) for key,_,_ in SETTINGS["amazon_sp"]}
        if not all(auth.values()):
            raise ValueError
        response = self.service.session.post("https://api.amazon.com/auth/o2/token",
                    data=dict(auth,grant_type="refresh_token"),timeout=self.service.timeout,allow_redirects=False)
        if response.status_code!=200:
            raise ValueError
        headers = {"x-amz-access-token":response.json()["access_token"],
                   "x-amz-date":datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
                   "User-Agent":"StoreOrganizer/0.1.11 (Language=Python)"}
        kind = "ASIN" if asin else {8:"EAN",12:"UPC",13:"EAN",14:"GTIN"}[len(code)]
        data = self.request("https://sellingpartnerapi-eu.amazon.com/catalog/2022-04-01/items",
                            dict(marketplaceIds=MARKET,identifiers=code,identifiersType=kind,
                                 includedData="summaries,identifiers,images",locale="it_IT"),headers)
        item, = data["items"]
        if data.get("numberOfResults",1)!=1:
            raise ValueError
        if not asin and not any(same_code(code,i.get("identifier")) for group in item["identifiers"]
                                if group.get("marketplaceId")==MARKET for i in group["identifiers"]
                                if i.get("identifierType") in ("UPC","GTIN","EAN","ISBN")):
            raise ValueError
        summary, = [s for s in item["summaries"] if s["marketplaceId"]==MARKET]
        images = [im for group in item.get("images",[]) if group["marketplaceId"]==MARKET
                  for im in group["images"] if im.get("variant")=="MAIN"]
        pic = max(images,key=lambda im: im.get("width",0),default={})
        return self.result(code,asin,item["asin"],summary,"itemName",text(summary,"modelNumber"),
                           text(summary.get("browseClassification") or {},"displayName"),text(pic,"link"))

    def keepa(self, code, asin):
        params = {"key":self.option("api_key"),"domain":8,"history":0}
        if asin:
            params["asin"] = code
        else:
            params.update(code=code, **{"code-limit":2})
        data = self.request("https://api.keepa.com/product",params,{"Accept-Encoding":"gzip"})
        item, = data["products"]
        if not asin and not any(same_code(code,v) for k in ("eanList","upcList","gtinList")
                                for v in (item.get(k) or [])):
            raise ValueError
        images = item.get("images") or []
        main = next((im for im in images if im.get("variant")=="MAIN"),images[0] if images else {})
        file = text(main,"l","m") or text(item,"imagesCSV").split(",")[0]
        image = "https://m.media-amazon.com/images/I/"+file if re.fullmatch(r"[\w.+-]+\.(?:jpg|jpeg|png|webp)",file,re.I) else ""
        category = text((item.get("categoryTree") or [{}])[-1],"name")
        return self.result(code,asin,item["asin"],item,"title",text(item,"model"),category,image)

    def result(self, code, by_asin, asin, row, name, model, category, image):
        if not text(row,name) or not re.fullmatch("[A-Z0-9]{10}",asin) or (by_asin and asin!=code):
            raise ValueError
        article = Article(code,text(row,name),brand=text(row,"brand","manufacturer"),category=category,
                          description=description(model,text(row,"partNumber"),"ASIN "+asin),
                          image_url=web_link(image),provenance=self.source)
        return LookupResult(True,self.source,article,raw_payload={"asin":asin,"search_url":"https://www.amazon.it/dp/"+asin})
