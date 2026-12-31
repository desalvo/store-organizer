from unittest.mock import Mock
import pytest
import requests

from app import db,routes
from app.code_utils import parse_code_payload
from app.plugins.equipment import EquipmentPlugin,MARKET
from app.plugins.product_codes import ProductCodePlugin
from app.external_services import ExternalLookupService


def response(payload):
    return Mock(status_code=200,json=lambda:payload)


def test_device_link_extracts_only_product_and_refreshes_locally(login,monkeypatch):
    client,h = login()
    assert b"provider.icecat.username" in client.get("/admin/providers").data
    assert b"amazon_sp" in client.get("/admin/plugins").data
    db.set_config("provider.icecat.enabled","1")
    db.set_config("provider.icecat.username","store")
    record = {"GTIN":["5397184119709"],"ProductName":"5587","Brand":"DELL",
              "BrandPartCode":"5587-9709","Category":{"Name":{"Value":"Notebook"}}}
    fetch = Mock(return_value=response({"data":{"GeneralInfo":record}}))
    monkeypatch.setattr(routes.plugin_manager.lookup_service.session,"get",fetch)
    link = "https://shop.invalid/01/05397184119709/21/PRIVATE?pass=secret"
    preview = client.post("/api/labels/catalog",data={"code":"05397184119709"},headers=h)
    assert preview.json["article"]["name"]=="5587" and not db.list_articles()
    for _ in range(2):
        result = client.post("/api/product-code",data={"code":link},headers=h)
        assert result.json["article"]["brand"]=="DELL" and "PRIVATE" not in repr(fetch.call_args)
    assert fetch.call_count==2 and len(db.list_articles())==1
    assert fetch.call_args.kwargs["params"]["GTIN"]=="05397184119709"
    assert not fetch.call_args.kwargs["allow_redirects"]
    mpn = client.post("/api/equipment",data={"brand":"Dell","mpn":"5587-9709"},headers=h)
    assert mpn.json["article"]["category"]=="Notebook" and len(db.list_articles())==1
    assert fetch.call_args.kwargs["params"]["ProductCode"]=="5587-9709"
    db.set_config("plugin.removed",'["icecat"]')
    assert client.post("/api/equipment",data={"brand":"Dell","mpn":"5587-9709"},headers=h).status_code==403


@pytest.mark.parametrize("key",["openproductsfacts","openpetfoodfacts","openbeautyfacts","openlibrary","goupc_api"])
def test_product_lookup(app,key):
    service=ExternalLookupService()
    plugin=ProductCodePlugin(service,key)
    assert not plugin.enabled()
    book = "9780140328721"
    item=dict(product_name="Bread",name="Bread",brands="Maker",brand="Maker",code=book)
    record={"code":book,"product":item,"ISBN:"+book:{"title":"Test","publishers":[{"name":"Printer"}]}}
    service.session.get=Mock(return_value=response(record))
    if key=="goupc_api":
        assert not plugin.lookup(parse_code_payload(book)).found and not service.session.get.called
        db.set_config("provider.goupc_api.api_key","test-only")
    result=plugin.lookup(parse_code_payload(book))
    assert result.found and result.article.brand==("Printer" if key=="openlibrary" else "Maker")
    assert not plugin.lookup(parse_code_payload("https://private.invalid/?key=123")).found
    assert "test-only" not in str(result.to_dict())
    record["code"]="5397184119709"
    record.pop("ISBN:"+book)
    assert not plugin.lookup(parse_code_payload(book)).found


def test_marketplace_apis_and_ambiguity(app):
    code = "B000012345"
    parsed = parse_code_payload("https://www.amazon.it/dp/"+code+"/ref=x?secret=abc")
    assert parsed=={"value":code,"raw":code,"type":"asin"}
    service=ExternalLookupService()
    keepa=EquipmentPlugin(service,"keepa")
    db.set_config("provider.keepa.api_key","test-only")
    item=dict(asin=code,title="Switch",manufacturer="Lab",model="123",images=[{"l":"logo.jpg"}])
    service.session.get=Mock(return_value=response({"products":[item]}))
    result=keepa.lookup(parsed)
    assert result.found and result.article.image_url.endswith("/logo.jpg") and "test-only" not in str(result)
    assert service.session.get.call_args.kwargs["params"]["domain"]==8
    service.session.get=Mock(return_value=response({"products":[item,item]}))
    assert not keepa.lookup(parsed).found
    service.session.get=Mock(side_effect=requests.Timeout("sensitive-example"))
    assert "sensitive-example" not in str(keepa.lookup(parsed))
    for prop in ("client_id","client_secret","refresh_token"):
        db.set_config("provider.amazon_sp."+prop,"test-only")
    service.session.post=Mock(return_value=response(dict(access_token="short-lived")))
    service.session.get=Mock(return_value=response({"items":[dict(asin=code,summaries=[
        dict(marketplaceId=MARKET,itemName="Sonda",brand="Test")])]}))
    seller=EquipmentPlugin(service,"amazon_sp")
    result=seller.lookup(parsed)
    assert result.found and "short-lived" not in str(result) and "test-only" not in str(result)
    assert service.session.get.call_args.kwargs["headers"]["x-amz-access-token"]=="short-lived"
    assert service.session.get.call_args.kwargs["params"]["identifiersType"]=="ASIN"
    assert not service.session.post.call_args.kwargs["allow_redirects"]
