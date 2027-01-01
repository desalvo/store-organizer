"""Optional, per-shop PN queries. Keep credentials and upstream responses off the client."""
from datetime import datetime, timezone
import hmac
import json
import re
import time

from flask import current_app
from flask_login import current_user
from itsdangerous import URLSafeTimedSerializer, BadData
import requests

from .database import warehouse_id
from . import db, market_scan
from .catalog import normalize_barcode
from .plugins.equipment import MARKET, SETTINGS
from .metadata import APP_VERSION
from .plugins.marketplaces import SHOPS

# Form captions, never credentials.
EBAY_CERT_CAPTION = "Cert ID"
ALI_APP_CAPTION = "App Secret"
FIELDS = {
    "ebay": {"client_id": "App ID", "client_secret": EBAY_CERT_CAPTION},
    "aliexpress": {"app_key": "App Key", "app_secret": ALI_APP_CAPTION},
    "mouser": {"api_key": "API key"},
    "farnell": {"api_key": "API key"},
    "amazon_sp": {name: label for name, label, _ in SETTINGS["amazon_sp"]},
}
_ERRORS = (ValueError, KeyError, TypeError, IndexError, AttributeError, RecursionError, OverflowError)


def credentials(key, providers):
    name = "amazon_sp" if key == "amazon" else key
    if name not in FIELDS or name not in providers or (key == "amazon" and "amazon_it" not in providers):
        return {}
    prefix = f"provider.{name}."
    if db.get_config(prefix + "pn_enabled", "0") != "1":
        return {}
    values = {k: db.get_config(prefix+k, "").strip() for k in FIELDS[name]}
    return values if all(values.values()) else {}


def _request(method, endpoint, **kwargs):
    # Fixed endpoints only. Never log upstream errors (some URLs include API keys).
    body = bytearray()
    deadline = time.monotonic() + 8
    with requests.request(method, endpoint, timeout=(3, 5), allow_redirects=False,
                          stream=True, **kwargs) as response:
        if response.status_code != 200:
            raise ValueError
        for chunk in response.iter_content(16384):
            if time.monotonic() > deadline or len(body) + len(chunk) > 1024 * 1024:
                raise ValueError
            body.extend(chunk)
    return json.loads(body)


def _rows(key, pn, auth):
    if key == "ebay":
        token = _request("POST", "https://api.ebay.com/identity/v1/oauth2/token",
                         auth=(auth["client_id"], auth["client_secret"]),
                         data={"grant_type": "client_credentials", "scope": "https://api.ebay.com/oauth/api_scope"})
        result = _request("GET", "https://api.ebay.com/buy/browse/v1/item_summary/search",
                          headers={"Authorization": "Bearer " + token["access_token"],
                                   "X-EBAY-C-MARKETPLACE-ID": "EBAY_IT"}, params={"q": pn, "limit": 8})
        return result.get("itemSummaries", [])
    if key == "aliexpress":
        params = dict(method="aliexpress.affiliate.product.query", app_key=auth["app_key"],
                      sign_method="sha256", timestamp=str(int(time.time()*1000)), v="2.0", format="json",
                      keywords=pn, target_language="IT", target_currency="EUR", country="IT", page_size="10")
        message = "".join(k + params[k] for k in sorted(params))
        params["sign"] = hmac.new(auth["app_secret"].encode(), message.encode(), "sha256").hexdigest().upper()
        result = _request("POST", "https://api-sg.aliexpress.com/sync", data=params)
        return result["aliexpress_affiliate_product_query_response"]["resp_result"]["result"]["products"]["product"]
    if key == "mouser":
        result = _request("POST", "https://api.mouser.com/api/v1/search/partnumber",
                          params={"apiKey": auth["api_key"]},
                          json={"SearchByPartRequest": {"mouserPartNumber": pn, "partSearchOptions": "Exact"}})
        return result["SearchResults"]["Parts"]
    if key == "farnell":
        result = _request("GET", "https://api.element14.com/catalog/products", params={
            "term": "manuPartNum:" + pn, "storeInfo.id": "it.farnell.com",
            "resultsSettings.offset": 0, "resultsSettings.numberOfResults": 8,
            "resultsSettings.responseGroup": "medium", "callInfo.apiKey": auth["api_key"],
            "callInfo.responseDataFormat": "JSON"})
        return result["manufacturerPartNumberSearchReturn"]["products"]
    if key == "amazon":
        token = _request("POST", "https://api.amazon.com/auth/o2/token", data=dict(auth, grant_type="refresh_token"))
        result = _request("GET", "https://sellingpartnerapi-eu.amazon.com/catalog/2022-04-01/items",
                          headers={"x-amz-access-token": token["access_token"],
                                   "x-amz-date": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
                                   "User-Agent": f"StoreOrganizer/{APP_VERSION} (Language=Python)"},
                          params=dict(marketplaceIds=MARKET, keywords=pn, pageSize=8,
                                      includedData="summaries,images", locale="it_IT"))
        return result["items"]
    raise ValueError


def _text(value, cap=220):
    return " ".join(value.split())[:cap] if isinstance(value, str) else ""


def _candidate(key, pn, row):
    brand = image = price = currency = asin = ""
    mpn = row.get("mpn")
    if key == "ebay":
        url, title = row["itemWebUrl"], row["title"]
        image = (row.get("image") or {}).get("imageUrl")
        offer = row.get("price") or {}
        price, currency = offer.get("value"), offer.get("currency")
    elif key == "aliexpress":
        url = f'https://it.aliexpress.com/item/{row["product_id"]}.html'
        title, image = row["product_title"], row.get("product_main_image_url")
        price, currency = row.get("target_sale_price"), row.get("target_sale_price_currency")
    elif key == "mouser":
        url, title, mpn = row["ProductDetailUrl"], row["Description"], row["ManufacturerPartNumber"]
        brand, image = row.get("Manufacturer"), row.get("ImagePath")
        for tier in row.get("PriceBreaks") or []:
            if str(tier.get("Quantity")) == "1":
                price, currency = tier.get("Price"), tier.get("Currency")
                break
    elif key == "farnell":
        sku = str(row["sku"])
        if not re.fullmatch(r"[A-Za-z0-9-]+", sku):
            raise ValueError
        url = "https://it.farnell.com/dp/" + sku
        title, brand = row["displayName"], row.get("brandName")
        mpn = row.get("translatedManufacturerPartNumber") or row.get("manufacturerPartNumber")
    else:
        asin = row["asin"]
        if not re.fullmatch("[A-Z0-9]{10}", asin):
            raise ValueError
        url = market_scan.AMAZON + asin
        summary, = [s for s in row["summaries"] if s["marketplaceId"] == MARKET]
        title, brand, mpn = summary["itemName"], summary.get("brand"), summary.get("partNumber")
        main = [im for g in row.get("images", []) if g["marketplaceId"] == MARKET
                for im in g["images"] if im.get("variant") == "MAIN"]
        image = max(main, key=lambda im: im.get("width", 0), default={}).get("link")
    title = _text(title)
    url = market_scan.product_link(key, url)
    if not title or not url or len(url) > 1500 or (mpn and _text(mpn).casefold() != pn.casefold()):
        raise ValueError
    price = str(price).strip().strip("€$£ ").replace(",", ".")
    currency = _text(currency).upper()
    if not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,6})?", price) or not re.fullmatch("[A-Z]{3}", currency):
        price = currency = ""
    source = "Amazon.it" if asin else SHOPS[key].name
    ids = {"MPN": pn}
    if asin:
        ids["ASIN"] = asin
    return dict(name=title, barcode=asin or normalize_barcode(pn), ids=ids, final_url=url, brand=_text(brand),
                price=price, currency=currency, description="", source=source + " API",
                pictures=[image] if isinstance(image, str) and len(image) <= 1500 else [],
                offer={"Prezzo osservato": f"{price} {currency}"} if price else {},
                observed=datetime.now(timezone.utc).isoformat(timespec="minutes"))


def _signer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="reader-pn-v1")


def preview(key, pn, auth):
    products = {}
    try:
        rows = _rows(key, pn, auth)
        for row in rows[:40]:
            try:
                item = _candidate(key, pn, row)
            except _ERRORS:
                continue
            url = item["final_url"]
            title = item["name"]
            if item["price"]:
                title += " · " + item["price"] + " " + item["currency"]
            proof = _signer().dumps([current_user.get_id(), warehouse_id(), key, pn, item])
            products.setdefault(url, dict(name=title, url=url, proof=proof))
    except (*_ERRORS, requests.RequestException):
        return []
    return sorted(products.values(), key=lambda p: pn.casefold() not in p["name"].casefold())[:8]


def confirm(key, pn, link, proof):
    if len(proof) > 12000:
        return None
    try:
        user, warehouse, provider, code, item = _signer().loads(proof, max_age=600)
        if (warehouse == warehouse_id() and (user, provider, code) == (current_user.get_id(), key, pn)
                and link == item["final_url"] == market_scan.product_link(key, link)):
            return item
    except (BadData, *_ERRORS):
        return None
    return None
