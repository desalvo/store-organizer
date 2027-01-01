"""Local fixtures only. No live purchase data or credentials."""
import io
import json
from urllib.parse import urljoin

import cv2
import numpy as np
import pytest
import zxingcpp as zx

from app import db, company_web, locations, routes
from app.catalog import Article
from app.plugins.marketplaces import SHOPS

EAN = "4006381333931"
ASIN = "B00EXAMPLE"
DIRECT = "https://www.amazon.it/dp/"+ASIN
SEARCH = "https://www.amazon.it/s?k="+EAN


def scan(session, mode, code=EAN, **extra):
    client,h = session
    return client.post("/api/reader",data=dict(mode=mode,code=code,**extra),headers=h)


def fixture(code, kind):
    barcode = zx.create_barcode(code,kind)
    frame = np.array(zx.write_barcode_to_image(barcode,scale=5))
    return io.BytesIO(cv2.imencode(".png",frame)[1].tobytes()),"symbol.png"


def result(asin=ASIN,title="Tester"):
    return f'<div data-component-type="s-search-result" data-asin="{asin}"><h2><span>{title}</span></h2></div>'


def product(code=EAN):
    schema = {"@type":"Product","name":"Tester","brand":"Bench","gtin13":code,
              "offers":{"price":"8.15","priceCurrency":"EUR"}}
    return '<script type="application/ld+json">'+json.dumps(schema)+'</script>'


def stub(monkeypatch, pages):
    calls = []
    def fetch(url, limit, *, allow):
        calls.append(url)
        assert allow(url)
        assert not allow("https://www.amazon.it.evil.invalid/dp/"+ASIN)
        assert not allow("https://127.0.0.1/")
        assert not allow("http://www.amazon.it/dp/"+ASIN)
        return url,"text/html",pages[url].encode()
    monkeypatch.setattr(company_web,"fetch",fetch)
    return calls


def test_amazon_code_and_image_duplicate(login,monkeypatch):
    session = login()
    assert scan(session,"amazon").status_code==403
    db.set_config("provider.amazon_it.enabled","1")
    calls = stub(monkeypatch,{SEARCH:result()+result(),DIRECT:product()})
    assert scan(session,"amazon",photo=fixture(EAN,zx.BarcodeFormat.EAN13)).json["choices"] == [EAN]
    for code in ("4006381333932","00000000","https://else.invalid/"+EAN,"my note "+EAN):
        assert scan(session,"amazon",code).status_code==400
    assert not calls
    assert scan(session,"amazon").json == dict(created=True,target="/articles/"+ASIN)
    assert calls==[SEARCH,DIRECT]
    article = db.get_article(ASIN)
    assert article["shared"]["url"]==DIRECT and article["item_barcode"]==EAN
    assert article["quantity"]==0 and not article["batches"] and article["brand"]=="Bench"
    assert article["price"]=="8.15"
    for code in (ASIN,EAN,DIRECT+"?ref=test"):
        assert scan(session,"amazon",code).json==dict(target="/articles/"+ASIN)
    assert calls==[SEARCH,DIRECT]
    db.set_config("plugin.removed",'["amazon_it"]')
    assert scan(session,"amazon").status_code==403


def test_market_review_rechecks_evidence_and_never_guesses(login,monkeypatch):
    session = login()
    db.set_config("provider.amazon_it.enabled","1")
    pages = {SEARCH:result()+result("B00EXAMPL2"),DIRECT:product("9780306406157")}
    calls = stub(monkeypatch,pages)
    assert len(scan(session,"amazon").json["products"])==2 and calls==[SEARCH]
    assert not scan(session,"amazon",product_link=DIRECT,confirm_product=EAN).json["products"]
    assert db.get_article(ASIN) is None
    pages[DIRECT] = product("")
    pages[SEARCH] = result()
    assert scan(session,"amazon").json["products"][0]["url"]==DIRECT
    assert not db.get_article(ASIN)
    assert scan(session,"amazon",product_link=DIRECT,confirm_product=EAN).json["created"]


def test_refusals_and_opt_in(login,monkeypatch):
    client,h = session = login()
    db.set_config("provider.amazon_it.enabled","1")
    calls = stub(monkeypatch,{SEARCH:"<title>Robot Check</title>", DIRECT:"<html>Captcha</html>"})
    assert "target" not in scan(session,"amazon",product_link="https://else.invalid/product").json
    assert not calls
    assert scan(session,"amazon").json["market_url"]==SEARCH
    assert scan(session,"amazon",ASIN).json["market_url"]==DIRECT
    assert not db.list_articles()
    assert client.post("/api/reader",data=dict(mode="amazon",code=EAN)).status_code==400
    db.upsert_user("observer","Observer","","local",password="observer",role="reader", warehouse_ids=[1])
    reader,h = login("observer","observer")
    for mode in ("amazon","dispatch","destination"):
        assert scan((reader,h),mode).status_code==403
    assert reader.post("/api/reader/dispatch",headers=h,json={}).status_code==403
    assert reader.post("/api/batches/purchase-urls",headers=h,data={"q":"http"}).status_code==403
    assert calls==[SEARCH,DIRECT]


@pytest.mark.parametrize("key,path",[
    ("rs_online","/web/p/adattatori/1234567"), ("eprice","/Tester/d-1234567"),
    ("aliexpress","/item/100000000001.html"), ("farnell","/brand/tester/dp/1234567"),
    ("ebay","/itm/123456789012"), ("mouser","/ProductDetail/Brand/Tester")])
def test_each_marketplace(login,monkeypatch,key,path):
    session = login()
    client,h=session
    shop = SHOPS[key]
    assert scan(session,key).status_code==403
    client.post("/admin/plugins",headers=h,data=dict(op="enable",key=key))
    assert f'value="{key}" data-market' in client.get("/reader").text
    search = shop.search_url(EAN)
    assert any(r["search_url"]==search for r in routes.plugin_manager.search_links(EAN))
    url = urljoin(search,path)
    calls = stub(monkeypatch,{search:f'<a href="{path}?tracking=x">Tester</a>',url:product()})
    assert scan(session,key).json["created"] and calls==[search,url]
    assert db.get_article(EAN)["shared"]["url"] == url
    client.post("/admin/plugins",headers=h,data=dict(op="disable",key=key))
    assert scan(session,key).status_code==403


def test_destination_and_purchase_url(login):
    client,h = session = login()
    a,b,c = [locations.save(locations.fields(n,"Sala"))["uid"] for n in ("A","B","C")]
    db.upsert_article(Article("TEST1","Tester"))
    url = "https://docs.invalid/ordini?id=1"
    client.post("/articles/TEST1/batches",headers=h,data=dict(location_id=a,quantity=4,purchase_url=url))
    batch, = db.list_article_batches("TEST1")
    bid = batch["id"]
    assert batch["purchase_url"]==url
    db.execute("UPDATE locations SET legacy_qr='old' WHERE uid=:uid",dict(uid=b))
    for value in (b, "old","https://old.invalid/locations/"+b,"SOL:"+str(int(b,16)),"STORE-ORGANIZER-LOCATION:"+b):
        assert scan(session,"destination",value,origin=a).json==dict(uid=b,label="Sala / B")
    assert scan(session,"destination",photo=fixture("SOL:"+str(int(b,16)),zx.BarcodeFormat.Code128)).json["choices"]==["SOL:"+str(int(b,16))]
    for value in (a, "SOA:TEST1","SOB:"+str(bid),"fake","SOL:"+str(2**128)):
        assert scan(session,"destination",value,origin=a).status_code==409
    db.execute("UPDATE locations SET legacy_qr='old' WHERE uid=:uid",dict(uid=c))
    assert scan(session,"destination","old",origin=a).status_code==409
    data = dict(quantity=2,origin=a,available=4,location_id=b)
    path=f"/batches/{bid}/transfer"
    client.post(path,headers=h,data=dict(data,destination_code=c))
    assert db.get_article_batch(bid)["quantity"]==4
    client.post(path,headers=h,data=dict(data,destination_code=b))
    lots = db.list_article_batches("TEST1")
    assert {lot["location_id"] for lot in lots} == {a,b}
    assert all(lot["purchase_url"]==url for lot in lots)
    other = "https://docs.invalid/ordini?id=2"
    db.create_article_batch("TEST1",2,purchase_url=other)
    def suggest(q):
        return client.post("/api/batches/purchase-urls",headers=h,data=dict(q=q)).json["urls"]
    assert suggest("dOcS.")==[url,other] and not suggest("%")
    for bad in ("javascript:alert(1)","https://user:pass@docs.invalid/","file:///tmp/x"):
        assert client.post(f"/api/batches/{bid}",headers=h,json=dict(purchase_url=bad)).status_code==409
    assert db.get_article_batch(bid)["purchase_url"]==url
    assert client.post(f"/api/batches/{bid}",headers=h,json=dict(purchase_url="")).status_code==200
    assert not db.get_article_batch(bid)["purchase_url"]


def test_dispatch_requires_confirmation_and_rolls_back(login):
    client,h = session = login()
    for key in ("A1","B1"):
        db.upsert_article(Article(key,"Tester"))
        db.create_article_batch(key,3,serial_numbers=key+"-1\n"+key+"-2",notes="keep")
        db.execute("UPDATE articles SET pn_barcode='both' WHERE barcode=:key",dict(key=key))
    assert len(scan(session,"dispatch","both").json["dispatch"])==2
    lots = [scan(session,"dispatch",key).json["dispatch"][0] for key in ("SOA:A1","B1-2")]
    assert lots[1]["scanned"]=="B1-2"
    items = [dict(id=l["id"],revision=l["revision"],barcode=l["barcode"],serials=[l["serials"][1]],loose=1)
             for l in lots]
    def send(items,yes=True):
        return client.post("/api/reader/dispatch",headers=h,json=dict(items=items,confirm=yes))
    assert send(items,False).status_code==400
    assert send(items*2).status_code==400
    for changes in (dict(loose=2),dict(serials=["absent"]),dict(serials=["B1-1"]*2),
                    dict(revision="old"),dict(serials=[],loose=0)):
        assert send([items[0],dict(items[1],**changes)]).status_code==409
        assert db.get_article("A1")["quantity"]==3
    assert send(items).json["total"]==4
    assert send(items).status_code==409
    for key in ("A1","B1"):
        batch, = db.list_article_batches(key)
        assert batch["quantity"]==1 and batch["serial_numbers"]==key+"-1" and batch["notes"]=="keep"


def test_catalogue_api_and_old_batch_permissions(login,monkeypatch):
    from app.external_services import LookupResult
    client,h = session = login()
    db.set_config("provider.amazon_sp.enabled","1")
    sp = next(p for p in routes.plugin_manager.lookup_plugins if p.info.name=="amazon_sp")
    def lookup(parsed):
        assert parsed==dict(type="barcode",value=EAN)
        return LookupResult(True,sp.source,Article(EAN,"Cavo"),raw_payload={"asin":ASIN})
    monkeypatch.setattr(sp,"lookup",lookup)
    calls = stub(monkeypatch,{})
    assert scan(session,"amazon").json["created"] and not calls
    assert db.get_article(ASIN)["shared"]["url"]==DIRECT
    url = "https://docs.invalid/private"
    assert client.post("/api/articles/"+ASIN+"/quantity",headers=h,json=dict(quantity=3,purchase_url=url)).status_code==200
    lot, = db.list_article_batches(ASIN)
    assert lot["purchase_url"]==url
    db.upsert_user("observer","Observer","","local",password="observer",role="reader", warehouse_ids=[1])
    reader,_=login("observer","observer")
    for path in ("/api/articles","/api/articles/"+ASIN,"/articles/"+ASIN,"/batches/"+str(lot["id"])):
        assert url not in reader.get(path).text


def test_confirmed_zero_issue_keeps_documentation(login):
    session=login()
    client,h=session
    url="https://docs.invalid/2027"
    db.upsert_article(Article("LAB","Strumento"))
    lot=db.create_article_batch("LAB",2,purchase_url=url)
    choice, = scan(session,"dispatch","SOB:"+str(lot["id"])).json["dispatch"]
    items=[dict(id=lot["id"],revision=choice["revision"],barcode="LAB",loose=2,serials=[])]
    assert client.post("/api/reader/dispatch",json=dict(items=items,confirm=True)).status_code==400
    assert client.post("/api/reader/dispatch",headers=h,json=dict(items=items,confirm=True)).json["total"]==2
    assert db.get_article_batch(lot["id"])["purchase_url"]==url
    assert db.get_article("LAB")["quantity"]==0 and scan(session,"dispatch","LAB").status_code==404


PN = "32013-003500-100-RS"
PART_PATHS = {
    "rs_online": "/web/p/adattatori/1234567", "eprice": "/Tester/d-1234567",
    "aliexpress": "/item/100000000001.html", "farnell": "/brand/tester/dp/1234567",
    "ebay": "/itm/123456789012", "mouser": "/ProductDetail/Brand/Tester",
    "amazon": "/dp/"+ASIN,
}


def part_page(mpn=PN, gtin=EAN):
    schema = {"@type":"Product", "name":"Connettore "+PN, "mpn":mpn, "gtin13":gtin}
    return '<script type="application/ld+json">'+json.dumps(schema)+'</script>'


@pytest.mark.parametrize("key", [*SHOPS, "amazon"])
def test_part_number_requires_confirmation_everywhere(login, monkeypatch, key):
    session = login()
    assert scan(session, key, PN).status_code == 403
    plugin = "amazon_it" if key == "amazon" else key
    db.set_config(f"provider.{plugin}.enabled", "1")
    search = "https://www.amazon.it/s?k="+PN if key=="amazon" else SHOPS[key].search_url(PN)
    assert PN in search and any(l["search_url"]==search for l in routes.plugin_manager.search_links(PN))
    url = urljoin(search, PART_PATHS[key])
    listing = result(title=PN) if key=="amazon" else f'<a href="{url}?ref=ads">{PN}</a>'
    pages = {search:listing, url:part_page()}
    calls = stub(monkeypatch, pages)
    if key == "amazon":
        for name in ("keepa", "amazon_sp"):
            db.set_config(f"provider.{name}.enabled","1")
            provider = next(p for p in routes.plugin_manager.lookup_plugins if p.info.name==name)
            monkeypatch.setattr(provider, "lookup", lambda *a: pytest.fail("PN sent to GTIN API"))
    review = scan(session, key, PN).json
    assert review["market_url"] == search and review["products"] == [dict(name=PN,url=url)]
    assert calls == [search] and not db.list_articles()
    assert scan(session,key,PN,product_link=url,confirm_product="other").json["products"]
    assert not db.list_articles()
    pages[url] = part_page(mpn="ANOTHER-42")
    assert not scan(session,key,PN,product_link=url,confirm_product=PN).json["products"]
    assert not db.list_articles()
    pages[url] = part_page(mpn=PN.lower())
    primary = ASIN if key=="amazon" else EAN
    target = "/articles/"+primary
    assert scan(session,key,PN,product_link=url,confirm_product=PN).json == dict(created=True,target=target)
    article = db.get_article(primary)
    assert article["quantity"]==0 and article["pn_barcode"]==PN and article["item_barcode"]==EAN
    assert article["shared"]["url"]==url and article["shared"]["ids"]["MPN"]==PN
    assert scan(session,key,PN.lower()).json == scan(session,key,EAN).json == dict(target=target)
    assert calls == [search,url,url,url]


def test_part_number_photo_fallback_and_local_conflicts(login,monkeypatch):
    session = login()
    db.set_config("provider.aliexpress.enabled","1")
    search = SHOPS["aliexpress"].search_url(PN)
    url = urljoin(search,PART_PATHS["aliexpress"])
    calls = stub(monkeypatch,{search:"<title>Robot Check</title>",url:part_page("", "")})
    assert scan(session,"aliexpress",photo=fixture(PN,zx.BarcodeFormat.Code128)).json["choices"] == [PN]
    for code in ("a note 14", "https://outside.invalid/A12", "4006381333932", "00000000",
                 "someone2@example.com","../path-01", "part-42\nanother", "123"*27):
        assert scan(session,"aliexpress",code).status_code==400
    assert not calls
    review = scan(session,"aliexpress",PN).json
    assert review["market_url"]==search and review["public"] and not review["products"]
    assert not scan(session,"aliexpress",PN,product_link="https://else.invalid/item/123.html").json["products"]
    assert calls==[search]
    assert scan(session,"aliexpress",PN,product_link=url+"?ref=test").json["products"][0]["url"]==url
    assert not db.list_articles()
    saved = scan(session,"aliexpress",PN,product_link=url,confirm_product=PN).json
    primary = PN.replace("-","")
    assert saved["created"] and db.get_article(primary)["pn_barcode"] == PN
    db.upsert_article(Article("TEST2","Duplicato"))
    db.execute("UPDATE articles SET pn_barcode=:pn WHERE barcode='TEST2'",dict(pn=PN))
    response = scan(session,"aliexpress",PN)
    assert response.status_code == 409 and len(response.json["matches"])==2
    assert calls == [search,url,url]


def test_pn_cannot_be_confused_with_embedded_gtin(login,monkeypatch):
    session = login()
    db.set_config("provider.amazon_sp.enabled","1")
    assert scan(session,"amazon",PN).status_code == 400
    db.set_config("provider.ebay.enabled","1")
    db.upsert_article(Article(EAN,"Altro"))
    pn = "ABC-"+EAN+"-01"
    search = SHOPS["ebay"].search_url(pn)
    assert any(r["search_url"]==search for r in routes.plugin_manager.search_links(pn))
    url = urljoin(search,PART_PATHS["ebay"])
    calls = stub(monkeypatch,{search:f'<a href="{url}">Proposta</a>',url:part_page(pn)})
    assert scan(session,"ebay",pn).json["market_url"]==search
    assert scan(session,"ebay",pn,product_link=url,confirm_product=pn).json==dict(target="/articles/"+EAN)
    assert not db.get_article(EAN)["pn_barcode"] and calls == [search,url]


def test_pn_keeps_only_trusted_candidates_and_prioritizes_late_hits(login, monkeypatch):
    session = login()
    db.set_config("provider.ebay.enabled", "1")
    search = SHOPS["ebay"].search_url(PN)
    links = "".join(f'<a href="/itm/{i}">Altra variante {i}</a>' for i in range(10))
    target = "https://www.ebay.it/itm/10000"
    calls = stub(monkeypatch, {search:links + f'<a href="{target}">{PN}</a>'})
    review = scan(session,"ebay",PN).json
    assert len(review["products"]) == 8
    assert review["products"][0] == dict(name=PN,url=target)
    assert calls == [search] and not db.list_articles()


def test_pn_structured_results_and_conflicting_metadata(login, monkeypatch):
    session = login()
    db.set_config("provider.aliexpress.enabled", "1")
    pn = "007+A/42.3"
    search = SHOPS["aliexpress"].search_url(pn)
    assert "007%2BA%2F42.3" in search
    url = urljoin(search, PART_PATHS["aliexpress"])
    items = [{"item":{"url":link,"name":pn}} for link in
             ("https://invalid.invalid/item/123.html", "javascript:void(0)", url+"?ref=test", url)]
    listing = {"@graph":[{"@type":"ItemList", "itemListElement":items}]}
    pages = {search:'<script type="application/ld+json">'+json.dumps(listing)+'</script>',
             url:part_page(pn)+'<meta property="product:mpn" content="OTHER-001">'}
    calls = stub(monkeypatch,pages)
    assert scan(session,"aliexpress",pn).json["products"] == [dict(name=pn,url=url)]
    for mpn in (pn, [pn,"other-2"]):
        if isinstance(mpn,list):
            pages[url] = part_page(mpn)
        response = scan(session,"aliexpress",pn,product_link=url,confirm_product=pn)
        assert "non coincide" in response.json["error"] and not db.list_articles()
    assert calls == [search, url, url]


def test_reader_blur_needs_review_before_lookup(login, monkeypatch):
    from app import blurred_ean, labels
    session = login()
    db.set_config("provider.ebay.enabled", "1")
    monkeypatch.setattr(labels, "_symbols", lambda gray: [])
    monkeypatch.setattr(blurred_ean, "recover", lambda gray: [EAN])
    calls = stub(monkeypatch, {})
    assert scan(session, "ebay", photo=fixture(EAN, zx.BarcodeFormat.EAN13)).json == dict(choices=[EAN], review=True)
    assert not calls and not db.list_articles()


@pytest.mark.parametrize("key", ["ebay", "aliexpress", "mouser", "farnell", "amazon"])
def test_authenticated_pn_workflow(login, monkeypatch, key):
    from app import market_api
    from app.plugins.equipment import MARKET
    session = login()
    plugin = key if key != "amazon" else "amazon_sp"
    fields = market_api.FIELDS[plugin]
    prefix = f"provider.{plugin}."
    db.set_config(prefix+"enabled", "1")
    if key == "amazon":
        db.set_config("provider.amazon_it.enabled", "1")
    for field in fields:
        db.set_config(prefix+field, "private-value")
    assert b"private-value" not in session[0].get("/admin/providers").data
    assert not market_api.credentials(key, routes.market_scan.active(routes.plugin_manager))
    db.set_config(prefix+"pn_enabled", "1")
    seen = []
    def query(method, url, **kw):
        seen.append(url)
        if "token" in url:
            return dict(access_token="private-value")
        assert PN in str(kw)
        if key == "ebay":
            valid = dict(title=PN, itemWebUrl="https://www.ebay.it/itm/123456789012?ref=a",
                         price=dict(value="13.45",currency="EUR"))
            return dict(itemSummaries=[None,dict(valid,itemWebUrl="https://outside.invalid/itm/1234"), valid, valid])
        if key == "aliexpress":
            assert len(kw["data"]["sign"]) == 64 and "app_secret" not in kw["data"]
            products = dict(product=[dict(product_title=PN,product_id="100000000001",
                                          target_sale_price="13.45",target_sale_price_currency="EUR")])
            return dict(aliexpress_affiliate_product_query_response=dict(resp_result=dict(result=dict(products=products))))
        if key == "mouser":
            row = dict(ManufacturerPartNumber=PN, Description=PN, Manufacturer="Tech",
                       ProductDetailUrl="https://www.mouser.it/ProductDetail/Brand/Tester",
                       PriceBreaks=[dict(Quantity=1,Price="13,45 €",Currency="EUR")])
            return dict(SearchResults=dict(Parts=[dict(row,ManufacturerPartNumber="BAD-123",
                              ProductDetailUrl="https://www.mouser.it/ProductDetail/Brand/Other"),row]))
        if key == "farnell":
            return dict(manufacturerPartNumberSearchReturn=dict(products=[
                dict(sku="12345",translatedManufacturerPartNumber=PN,displayName=PN)]))
        assert kw["params"]["keywords"] == PN
        return dict(items=[dict(asin=ASIN, summaries=[dict(itemName=PN,partNumber=PN,marketplaceId=MARKET)])])
    monkeypatch.setattr(market_api, "_request", query)
    pages = stub(monkeypatch, {})
    response = scan(session,key,PN)
    product, = response.json["products"]
    assert PN in product["name"] and b"private-value" not in response.data
    assert not db.list_articles()
    proof = product["proof"]
    form = dict(product_link=product["url"], confirm_product=PN, api_proof=proof)
    for change in (dict(api_proof="x"+proof), dict(confirm_product=""), dict(product_link="https://example.org")):
        assert scan(session,key,PN,**{**form, **change}).status_code == 400
    assert scan(session,key,"XYZ-123",**dict(form,confirm_product="XYZ-123")).status_code == 400
    db.set_config(prefix+"pn_enabled", "0")
    assert scan(session,key,PN,**form).status_code == 400 and not db.list_articles()
    db.set_config(prefix+"pn_enabled", "1")
    assert scan(session,key,PN,**form).json["created"]
    article, = db.list_articles()
    assert article["quantity"] == 0 and article["pn_barcode"] == PN
    if key in ("ebay", "mouser", "aliexpress"):
        assert str(article["price"]) == "13.45"
    assert not pages and len(seen) == (2 if key in ("ebay","amazon") else 1)


def test_api_failure_preserves_public_review(login, monkeypatch):
    from app import market_api
    session = login()
    for name in ("pn_enabled","enabled","app_key","app_secret"):
        db.set_config("provider.aliexpress."+name, "1")
    def timeout(*args, **kwargs):
        raise market_api.requests.Timeout("private-value")
    monkeypatch.setattr(market_api, "_request", timeout)
    url = SHOPS["aliexpress"].search_url(PN)
    calls = stub(monkeypatch, {url:'<a href="/item/12345.html">Test PN</a>'})
    review = scan(session, "aliexpress", PN)
    assert calls == [url] and review.json["products"][0]["name"] == "Test PN"
    assert b"private-value" not in review.data and not db.list_articles()
