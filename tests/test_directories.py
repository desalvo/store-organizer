from unittest.mock import patch
import pytest
import qrcode

from app import db, locations, profiles, company_web, amazon_share
from app.catalog import Article


def test_location_migration_permissions_and_lifecycle(login):
    client,h = login()
    db.upsert_article(Article("L03","Sonda"))
    lot = db.create_article_batch("L03",3)
    db.execute("UPDATE article_batches SET location='Lab/A3' WHERE id=:id",lot)
    db.execute("DELETE FROM app_schema_migrations WHERE version='0.1.5-001'")
    db.init_db()
    db.init_db()
    place, = locations.listing()
    assert (place["name"],place["position"],place["units"]) == ("A3","Lab",3)
    uid = place["uid"]
    path = "/locations/"+uid
    assert client.post("/api/locations",data={"name":"Test"}).status_code==400
    assert client.post("/api/locations",headers=h,data={"name":"a3","position":"lab"}).status_code==409
    assert client.post("/locations",headers=h,data={"name":"A4"}).location.startswith("/locations/")
    new = client.post("/api/locations",headers=h,data={"name":"A5","notes":"note"})
    assert new.status_code==201
    for data in ({"location":"arbitraria"},{"location_id":"unknown"}):
        assert client.post("/articles/L03/batches",headers=h,data=dict(data,quantity=3)).status_code==400
        assert client.post(f"/api/batches/{lot['id']}",headers=h,json=dict(data,quantity=2)).status_code==400
    assert client.post(path+"/edit",headers=h,data=dict(name="B3",position="Lab",notes="nota")).location==path
    assert db.get_article_batch(lot["id"])["location"]=="Lab / B3"
    assert client.post(path+"/delete",headers=h).location==path
    assert client.get(path).status_code==200
    with patch("qrcode.make",wraps=qrcode.make) as qr:
        response = client.get(path+"/qr.svg?download=1",headers={"X-Forwarded-Proto":"https"})
        assert qr.call_args.args[0]=="https://localhost"+path
        assert response.mimetype=="image/svg+xml" and b"<svg" in response.data
        assert "attachment" in response.headers["Content-Disposition"]
    client.post(f"/batches/{lot['id']}/update",data={"location_id":new.json["uid"]},headers=h)
    assert db.get_article_batch(lot["id"])["location"]=="A5"
    assert client.post(path+"/delete",headers=h).location=="/locations"
    assert client.get(path).status_code==404
    assert db.get_article("L03")["quantity"]==3
    db.upsert_user("reader","Reader","","local","sample",role="reader", warehouse_ids=[1])
    reader,h = login("reader","sample")
    assert b"data-add-location" not in reader.get("/articles/L03").data
    assert reader.get("/locations/"+new.json["uid"]).status_code==200
    for url in ("/api/locations","/api/brands/web","/api/equipment","/api/amazon-share","/api/labels/catalog"):
        assert reader.post(url,headers=h).status_code==403


def test_initial_and_label_location(login):
    client,h = login()
    place=locations.save(locations.fields("Fondo"))
    for name,url in [("M01","/api/articles/manual"),("M02","/api/articles/from-label")]:
        result = client.post(url,headers=h,data=dict(barcode=name,name=name,quantity=5,location_id=place["uid"]))
        assert result.status_code in (200,201), result.data[:160]
        assert db.list_article_batches(name)[0]["location_id"]==place["uid"]


def test_web_preview_and_automatic_enrichment(login,monkeypatch):
    client,h = login()
    url = "https://maker.invalid/"
    page = b'''<script type="application/ld+json">{"@graph":[{"@type":"Organization","name":"Maker",
        "logo":{"url":"/logo.png"},"address":{"addressCountry":"IT","addressLocality":"Milano"},
        "taxID":"IT-test","telephone":"12345","description":"Strumenti","email":"a@example.invalid"}]}</script>'''
    def fake(address,*args):
        if address.endswith("logo.png"):
            return address,"image/png",b"png"
        assert address==url
        return address,"text/html",page
    monkeypatch.setattr(company_web,"fetch",fake)
    data = client.post("/api/brands/web",headers=h,data={"url":url}).json
    assert data["data"]["address"]=="Milano, IT" and data["preview"].startswith("data:image/")
    assert db.get_brand("Maker") is None
    db.upsert_brand("Maker",website_url=url,source_url=url+"original",logo_url="/uploads/producer-logos/old.png")
    profiles.save("Maker",{},{"phone":"555","notes":"Testo mio"})
    monkeypatch.setattr("app.routes._google_brand_candidates",lambda name: pytest.fail("No search for known site"))
    for _ in range(2):
        assert client.post("/brands/Maker/refresh",headers=h).status_code==302
    card = db.get_brand_summary("Maker")
    assert card["source_url"]==url+"original" and card["image_url"].endswith("old.png")
    assert card["profile"]["phone"]=="555" and card["profile"]["notes"]=="Testo mio"
    assert card["profile"]["description"]=="Strumenti" and card["profile"]["email"]=="a@example.invalid"
    assert b"IT-test" in client.get("/operators/producers").data
    db.set_config("provider.google_web.enabled","0")
    assert client.post("/brands/Maker/refresh",headers=h).status_code==403


@pytest.mark.parametrize("host",["127.0.0.1","::1","10.0.0.2","169.254.169.254","192.168.100.4"])
def test_web_private_addresses(monkeypatch,host):
    monkeypatch.setattr(company_web.socket,"getaddrinfo",lambda *a,**k:[(0,0,0,0,(host,443))])
    with pytest.raises(ValueError):
        company_web.fetch("https://test.invalid/")


def test_shared_product_link(login,monkeypatch):
    client,h = login()
    canonical = "https://www.amazon.it/dp/B000012345"
    def public(url,size,*,allow):
        assert url=="https://amzn.eu/d/Ab3c45"
        assert allow(canonical) and not allow("https://evil.invalid/dp/B000012345")
        return canonical,"text/html",b"""<span id="productTitle">Hub USB</span>
            <img id="landingImage" src="https://m.media-amazon.com/images/I/hub.jpg">
            <table><tr><th>Marca</th><td>Tech</td></tr><tr><th>Modello</th><td>M02</td></tr></table>"""
    monkeypatch.setattr(company_web,"fetch",public)
    monkeypatch.setattr("app.shared_products.photo",lambda url,thumb:b"test")
    result = client.post("/api/amazon-share",headers=h,data={"link":"Guarda https://amzn.eu/d/Ab3c45?tag=tracking"})
    article = result.json["article"]
    assert article["name"]=="Hub USB" and article["brand"]=="Tech" and "M02" in article["description"]
    assert article["barcode"]=="B000012345" and article["photos"][0]["url"].endswith("hub.jpg")
    assert db.get_article("B000012345") is None and b"tracking" not in result.data
    assert amazon_share.shared_link("https://www.amazon.it/a-product/dp/B000012345/ref=abc?abc")== (canonical,"B000012345")
    for value in ("https://www.amazon.it.invalid/dp/B000012345","https://www.amazon.it@evil.invalid/dp/B000012345",
                  "https://www.amazon.it/s?k=test","file:///tmp/test"):
        assert client.post("/api/amazon-share",headers=h,data={"link":value}).status_code==400
    with pytest.raises(ValueError):
        amazon_share.product(canonical,"B000012345","<title>Robot Check</title>")


def test_public_offer_and_batch_history(login,monkeypatch):
    import json
    import re
    from scripts.check_vision import label
    client,h = login()
    record = {"@type":"Product","brand":{"name":"Nodo"},"name":"Switch","mpn":"SW-08",
              "sku":"SKU-07","image":["/a.jpg","/b.jpg"],"description":"8 porte",
              "offers":{"price":"22.50","priceCurrency":"EUR","seller":{"name":"Casa"},
                        "availability":"https://schema.org/InStock","itemCondition":"https://schema.org/NewCondition"}}
    def fake(url,*args,**kwargs):
        if url.endswith(".jpg"):
            return url,"image/jpeg",label(["Brand: NOVA"])
        return "https://shop.invalid/prodotto","text/html",(
            '<script type="application/ld+json">'+json.dumps(record)+'</script>').encode()
    monkeypatch.setattr(company_web,"fetch",fake)
    link = "https://short.invalid/item"
    item = client.post("/api/product-link",data={"link":link},headers=h).json["article"]
    assert item["barcode"]=="SW-08" and item["offer"]["Venditore"]=="Casa" and item["price"]=="22.50"
    assert item["offer"]["Disponibilità"]=="InStock" and len(item["photos"])==2
    data = {k:v for k,v in item.items() if isinstance(v,str)}
    data.update(shared_image=[im["url"] for im in item["photos"]],shared_ids=json.dumps(item["ids"]),
                shared_offer=json.dumps(item["offer"]),quantity=4,purchase_unit_price="14")
    assert client.post("/api/articles/manual",data=data,headers=h).status_code==200
    assert client.post("/api/articles/manual",data=data,headers=h).status_code==409
    local=db.get_article("SW08")
    assert local["price"]=="22.50" and local["shared"]["url"]==link
    assert len(local["shared"]["photos"])==1 and client.get(local["image_url"]).status_code==200
    html=client.get("/articles/SW08").get_data(as_text=True)
    assert link in html and "https://shop.invalid/prodotto" in html and "SKU-07" in html
    lot,=local["batches"]
    path=f"/batches/{lot['id']}"
    assert link in client.get(path).get_data(as_text=True)
    record["offers"].update(price="19,60",seller={"name":"Altra"})
    proposed=client.post(path+"/offer",data={"action":"preview","link":"https://shop.invalid/other"},headers=h)
    html=proposed.get_data(as_text=True)
    assert "Altra" in html and "Casa" in html and "19.60" in html
    proof=re.search('name="proof" value="([^"]+)"',html)[1]
    assert client.post(path+"/offer",data={"action":"confirm","proof":proof+"bad"},headers=h).status_code==409
    assert client.post(path+"/offer",data={"action":"confirm","proof":proof},headers=h).status_code==302
    assert client.post(path+"/offer",data={"action":"confirm","proof":proof},headers=h).status_code==409
    batch=db.get_article_batch(lot["id"])
    assert batch["purchase_unit_price"]=="14" and batch["quantity"]==4 and db.get_article("SW08")["price"]=="22.50"
    assert json.loads(batch["offer_data"])["history"][0]["offer"]["Venditore"]=="Altra"
    assert client.post(path+"/offer",data={"action":"reset"},headers=h).status_code==302
    assert link in client.get(path).get_data(as_text=True)


def test_transfer_and_snapshot(login):
    client,h = login()
    left = locations.save(locations.fields("A"))
    right = locations.save(locations.fields("B"))
    db.upsert_article(Article("TEST1","Misuratore",brand="Pico"))
    db.upsert_article(Article("EMPTY","Esaurito"))
    lot = db.create_article_batch("TEST1",4,serial_numbers="111\n222\n333\n444",batch_code="ABC",
              notes="prova",location_id=left["uid"],purchase_currency="USD",purchase_unit_price="3.75")
    db.create_article_batch("TEST1",2,purchase_currency="EUR",purchase_unit_price="4")
    db.execute("UPDATE article_batches SET offer_data=:data WHERE id=:id",
               {"id":lot["id"], "data":'{"link":"https://example.org","history":[]}'})
    url = f"/batches/{lot['id']}/transfer"
    data = dict(quantity=2, origin=left["uid"], available=4, location_id=right["uid"],serial=["111","444"])
    assert client.post(url,data=data).status_code==400
    for invalid in [dict(quantity=0),dict(quantity=5),dict(serial=["111"]),dict(serial=["111","111"]),
                    dict(serial=["111","ZZZ"]),dict(location_id=left["uid"]),dict(location_id="")]:
        result = client.post(url,headers=h,data={**data,**invalid})
        assert result.status_code==302 and "#transfer" in result.location
        assert db.get_article_batch(lot["id"])["quantity"]==4
    result = client.post(url,headers=h,data=data)
    target = int(result.location.rsplit("/",1)[1])
    assert target!=lot["id"]
    assert client.post(url,headers=h,data=data).status_code==409
    part, rest = db.get_article_batch(target),db.get_article_batch(lot["id"])
    assert part["quantity"]==rest["quantity"]==2
    assert (part["location"],part["serial_numbers"],rest["serial_numbers"])==("B","111\n444","222\n333")
    assert part["offer_data"]==rest["offer_data"] and part["notes"]=="prova"
    assert part["transfer_path"].split()==[str(lot["id"])]
    assert f'Archivio #{lot["id"]}' in client.get(result.location).text
    page = client.get("/inventory")
    assert page.status_code==200 and "15.00 USD" in page.text and "8.00 EUR" in page.text
    assert 'class="qty-total">6<' in page.text and 'class="qty-total">0<' in page.text
    filtered = client.get("/inventory",query_string={"place":right["uid"],"q":"pico","stock":"low"})
    assert 'class="qty-total">2<' in filtered.text and "7.50 USD" in filtered.text and "8.00 EUR" not in filtered.text
    csv = client.get("/inventory?export=csv&q=MISURATORE")
    assert csv.mimetype=="text/csv" and len(csv.text.splitlines())==4
    assert "TEST1" not in client.get("/inventory?stock=empty").text
    moved = client.post(url,headers=h,data=dict(data,available=2,serial=[]))
    assert moved.location==url.removesuffix("/transfer")
    assert db.get_article_batch(lot["id"])["location"]=="B"
    assert db.get_article("TEST1")["quantity"]==6
    assert len(db.list_article_batches("TEST1"))==3
    db.upsert_user("reader","Reader","","local","sample",role="reader", warehouse_ids=[1])
    reader,h = login("reader","sample")
    assert reader.get("/inventory").status_code==200
    assert reader.post(url,headers=h,data=dict(data,available=2,origin=right["uid"],location_id=left["uid"])).location=="/"
    assert db.get_article_batch(lot["id"])["location"]=="B"


def test_scanner_routes_local_codes_photos_and_roles(login):
    import io
    import cv2
    import numpy as np
    client,h = login()
    db.upsert_article(Article("LAB27","Tester"))
    shelf = locations.save(locations.fields("A43"))
    lot = db.create_article_batch("LAB27",1,location_id=shelf["uid"],batch_code="Set A")
    code = "STORE-ORGANIZER-BATCH:"+str(lot["id"])
    qr = qrcode.QRCode()
    qr.add_data(code)
    photo = np.array(qr.get_matrix(),dtype=np.uint8)
    raw = cv2.imencode(".png",cv2.resize(255*(1-photo),None,fx=8,fy=8,interpolation=cv2.INTER_NEAREST))[1].tobytes()
    scan = client.post("/api/reader",data={"photo":(io.BytesIO(raw),"qr.png")},headers=h)
    assert scan.json["choices"] == [code]
    assert client.post("/api/reader",data={"code":"LAB27"}).status_code==400
    assert client.post("/api/product-code",data={"code":code},headers=h).json["target"]==f"/batches/{lot['id']}"
    db.upsert_user("reader","Reader","","local","sample",role="reader", warehouse_ids=[1])
    reader,h = login("reader","sample")
    assert reader.get("/reader").status_code==200
    place = "/locations/"+shelf["uid"]
    for raw,mode,expected in [(code,"local",f"/batches/{lot['id']}"),("Set A","batch",f"/batches/{lot['id']}"),
                             ("https://old.invalid"+place,"local",place),("A43","place",place),
                             ("LAB27","local","/articles/LAB27")]:
        result = reader.post("/api/reader",headers=h,data={"code":raw,"mode":mode})
        assert result.json["target"]==expected
    assert reader.post("/api/reader",headers=h,data={"code":"ABC","mode":"intake"}).status_code==403
    assert reader.post("/api/reader",headers=h,data={"code":"ABC"}).status_code==404
    assert reader.post("/api/reader",headers=h,data={"code":"https://unknown.invalid/path"}).status_code==400
    assert db.get_article("ABC") is None
