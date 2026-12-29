import io
from types import SimpleNamespace
from unittest.mock import MagicMock

import cv2
import numpy as np
import pytest
import requests
import zxingcpp as zxing

from app import db, labels
from app.catalog import Article


def photo(image):
    return io.BytesIO(cv2.imencode(".png", image)[1].tobytes()), "label.png"


def text_label():
    image = np.full((420, 1250), 255, np.uint8)
    for i, line in enumerate(("Product: Gigabit Switch", "Brand: ACME", "SKU: ZX-457", "LOT: B314")):
        cv2.putText(image, line, (35, 80 + i * 95), cv2.FONT_HERSHEY_SIMPLEX, 1.8, 0, 3, cv2.LINE_AA)
    return photo(image)


def symbol(value, kind=zxing.BarcodeFormat.QRCode):
    code = zxing.create_barcode(value, kind)
    return photo(np.asarray(zxing.write_barcode_to_image(code, scale=8)))


def test_real_ocr_qr_ean_and_confirmed_photo(login, tmp_path, monkeypatch):
    client, headers = login()
    monkeypatch.setenv("SO_OCR_LANG", "eng")
    files = [text_label(), symbol("SKU: ZX-457"), symbol("8000500310427", zxing.BarcodeFormat.EAN13)]
    result = client.post("/api/articles/recognize", headers=headers, data={"photos": files})
    assert result.status_code == 200 and result.cache_control.no_store
    data = result.json
    assert len(data["photos"]) == 3
    assert data["fields"]["name"] == "Gigabit Switch"
    assert data["fields"]["brand"] == "ACME"
    assert data["fields"]["batch_code"] == "B314"
    assert data["fields"]["barcode"] == "8000500310427"
    assert any(o["value"] == "ZX-457" and "QR" in o["source"] for o in data["candidates"]["barcode"])
    assert data["warnings"] and not db.list_articles()
    assert not (tmp_path / "uploads").exists()
    save = dict(data["fields"], name="Nome corretto", barcode="ZX-457", model="PRO",
                serial_numbers="S001", quantity=2, image_file=text_label())
    response = client.post("/api/articles/from-label", headers=headers, data=save)
    assert response.status_code == 201
    saved = db.get_article("ZX457")
    assert saved["name"] == "Nome corretto" and "ZX-457" in saved["description"]
    assert saved["quantity"] == 2 and saved["batches"][0]["serial_numbers"] == "S001"
    assert client.get(saved["image_url"]).data.startswith(b"\xff\xd8")
    assert len(list((tmp_path / "uploads" / "article_images").iterdir())) == 1


def test_photo_access_limits_and_bad_images(login):
    client, headers = login()
    path = "/api/articles/recognize"
    assert client.post(path).status_code == 400
    assert client.post(path, headers=headers).status_code == 400
    invalid = {"photos": (io.BytesIO(b"bad"), "photo.png")}
    assert client.post(path, headers=headers, data=invalid).status_code == 400
    assert client.post(path, headers=headers, data={"photos": [text_label() for _ in range(5)]}).status_code == 400
    db.upsert_user("reader", "Reader", "", "local", "sample")
    reader, rh = login("reader", "sample")
    assert reader.post(path, headers=rh).status_code == 403
    assert reader.post("/api/articles/from-label", headers=rh).status_code == 403


def test_duplicate_is_read_only_even_after_manual_correction(login, monkeypatch):
    client, headers = login()
    db.upsert_article(Article("ZX457", "Originale"), quantity=3)
    monkeypatch.setattr(labels, "_ocr", lambda gray: "SKU: ZX-457")
    response = client.post("/api/articles/recognize", headers=headers, data={"photos": text_label()})
    assert response.json["candidates"]["barcode"][0]["existing"] == "Originale"
    payload = {"barcode": "ZX-457", "name": "Modifica", "quantity": 9}
    assert client.post("/api/articles/from-label", headers=headers, data=payload).status_code == 409
    assert db.get_article("ZX457")["quantity"] == 3
    assert db.get_article("ZX457")["name"] == "Originale"


def test_vision_opt_in_and_local_fallback(monkeypatch):
    monkeypatch.setenv("SO_LABEL_VISION_URL", "https://vision.invalid/v1/chat/completions")
    monkeypatch.setenv("SO_LABEL_VISION_MODEL", "test-vision")
    mock = MagicMock(return_value=SimpleNamespace(status_code=200, json=lambda: {
        "choices": [{"message": {"content": '{"name":"Alimentatore","brand":"ABC","barcode":"ZX02"}'}}]
    }))
    monkeypatch.setattr(requests, "post", mock)
    monkeypatch.setattr(labels, "_ocr", lambda gray: "SKU: ZX01\nS/N: A007\nModel: ALPHA")
    assert labels.recognize([text_label()[0]])["fields"]["serial_numbers"] == "A007"
    mock.assert_not_called()
    data = labels.recognize([text_label()[0], text_label()[0]], use_vision=True)
    assert data["fields"]["name"] == "Alimentatore"
    assert data["fields"]["barcode"] == "ZX01"
    assert len(mock.call_args.kwargs["json"]["messages"][0]["content"]) == 3
    mock.side_effect = requests.Timeout()
    data = labels.recognize([text_label()[0]], use_vision=True)
    assert data["fields"]["barcode"] == "ZX01" and data["warnings"]


@pytest.mark.parametrize("value,code", [
    ("https://example.invalid/part?sku=ACM-220", "ACM-220"),
    ('{"sku":"ZP44","brand":"ACME"}', "ZP44"),
    ("SKU-48032", "SKU-48032"),
    ("AB42F", "AB42F"),
])
def test_qr_contents_without_ocr(monkeypatch, value, code):
    monkeypatch.setattr(labels, "_ocr", MagicMock(side_effect=RuntimeError()))
    result = labels.recognize([symbol(value)[0]])
    assert result["fields"]["barcode"] == code
    assert result["warnings"]


def test_ambiguous_identifier_keeps_both_readings(monkeypatch):
    monkeypatch.setenv("SO_OCR_LANG", "ita+eng")
    ocr = MagicMock(side_effect=["Prodotto: Caffè\nModello: Caté", "Product: Coffee\nModel: Cat6"])
    monkeypatch.setattr(labels, "_ocr", ocr)
    data = labels.recognize([text_label()[0]])
    assert data["fields"]["name"] == "Caffè"
    assert data["fields"]["model"] == "Cat6"
    assert [item["value"] for item in data["candidates"]["model"]] == ["Cat6", "Caté"]
    assert ocr.call_args.kwargs["language"] == "eng"
    ocr.reset_mock()
    ocr.side_effect = ["Prodotto: Caffè\nModello: Alfa6"]
    assert labels.recognize([text_label()[0]])["fields"]["model"] == "Alfa6"
    assert ocr.call_count == 1


@pytest.mark.parametrize("degrees", [-5, 7])
def test_skewed_label_is_straightened_before_ocr(degrees):
    raw = np.frombuffer(text_label()[0].read(), dtype=np.uint8)
    gray = cv2.imdecode(raw, cv2.IMREAD_GRAYSCALE)
    h, w = gray.shape
    matrix = cv2.getRotationMatrix2D((w / 2, h / 2), degrees, .85)
    skewed = cv2.warpAffine(gray, matrix, (w, h), borderValue=255)
    corrected = labels._deskew(skewed)
    assert corrected is not skewed
    assert labels._deskew(corrected) is corrected
    assert labels._deskew(gray) is gray


@pytest.mark.parametrize("kind", [zxing.BarcodeFormat.DataMatrix, zxing.BarcodeFormat.Code128,
                                  zxing.BarcodeFormat.QRCode])
def test_gs1_preserves_gtin_lot_and_serial(kind, monkeypatch):
    monkeypatch.setattr(labels, "_ocr", lambda gray: "")
    if kind == zxing.BarcodeFormat.QRCode:
        payload = "https://example.invalid/01/09521234000006/22/CD/10/LOT%2F9/21/00453?17=280131"
        file = symbol(payload)[0]
    else:
        code = zxing.create_barcode("(01)09521234000006(17)280131(10)LOT/9(21)00453", kind, gs1=True)
        file = photo(np.asarray(zxing.write_barcode_to_image(code, scale=4)))[0]
    assert labels.recognize([file])["fields"] == {
        "barcode": "09521234000006", "batch_code": "LOT/9", "serial_numbers": "00453"}


def test_gs1_invalid_key_and_serial_do_not_become_product_codes(monkeypatch):
    monkeypatch.setattr(labels, "_ocr", lambda gray: "(10)LOT-1 (21)8000500310427")
    file = symbol("https://example.invalid/01/09521234000005/21/8000500310427")[0]
    assert labels.recognize([file])["fields"] == {"batch_code": "LOT-1", "serial_numbers": "8000500310427"}


def test_reviewed_batch_only_once_and_no_overwrite(login, monkeypatch):
    client, headers = login()
    db.upsert_article(Article("LAB55", "Alimentatore", brand="Lab"), quantity=3)
    monkeypatch.setattr(labels, "_ocr", lambda gray: "SKU: LAB-55\nLot: L77\nS/N: SR11")
    response = client.post("/api/articles/recognize", headers=headers, data={"photos": text_label()})
    match = response.json["candidates"]["barcode"][0]
    assert (match["existing"], match["quantity"]) == ("Alimentatore", 3)
    payload = dict(response.json["fields"], name="Altro", quantity=2, previous=3, existing=match["existing"],
                   last_batch=match["last_batch"])
    url = "/api/articles/from-label/batch"
    assert client.post(url, headers=headers, data=dict(payload, quantity=0)).status_code == 400
    assert client.post(url, headers=headers, data=payload).status_code == 201
    assert client.post(url, headers=headers, data=payload).status_code == 409
    item = db.get_article("LAB55")
    assert item["quantity"] == 5 and item["name"] == "Alimentatore" and item["brand"] == "Lab"
    assert item["batches"][0]["batch_code"] == "L77" and item["batches"][0]["serial_numbers"] == "SR11"
    payload.update(last_batch=item["batches"][0]["id"], previous=5)
    assert "Seriale" in client.post(url, headers=headers, data=payload).json["error"]
    assert db.get_article("LAB55")["quantity"] == 5
    db.upsert_user("reader", "Reader", "", "local", "sample")
    reader, rh = login("reader", "sample")
    assert reader.post(url, headers=rh, data=payload).status_code == 403
