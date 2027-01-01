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
    db.upsert_user("observer","Observer","","local",password="observer",role="reader")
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
    db.upsert_user("observer","Observer","","local",password="observer",role="reader")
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
