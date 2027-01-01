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
    db.upsert_user("reader", "Reader", "", "local", "sample", warehouse_ids=[1])
    reader, rh = login("reader", "sample")
    assert reader.post(path, headers=rh).status_code == 403
    assert reader.post("/api/articles/from-label", headers=rh).status_code == 403
    assert reader.post("/api/articles/photo-preview", headers=rh).status_code == 403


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
    assert data["vision_status"] == "unavailable" and not data["vision_proposals"]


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
    db.upsert_user("reader", "Reader", "", "local", "sample", warehouse_ids=[1])
    reader, rh = login("reader", "sample")
    assert reader.post(url, headers=rh, data=payload).status_code == 403


def test_serial_symbol_is_not_a_product_even_when_scanned_first(monkeypatch):
    # Two Code 39 stickers and the printed S/N on a different view of the same device.
    ocr = MagicMock(side_effect=["", "", "AC POWER ADAPTER\nS/N: 04120017 Rev.: B"])
    monkeypatch.setattr(labels, "_ocr", ocr)
    images = [symbol(code, zxing.BarcodeFormat.Code39)[0] for code in ("04120017", "0420-2120")]
    result = labels.recognize([*images, text_label()[0]])
    assert result["fields"] == {"name": "AC POWER ADAPTER", "barcode": "0420-2120", "serial_numbers": "04120017"}
    assert len(result["candidates"]["barcode"]) == 1


def test_serial_symbol_wins_over_ambiguous_ocr_and_is_never_an_article(monkeypatch):
    monkeypatch.setattr(labels, "_ocr", lambda gray: "S/N: XC7O4A")
    result = labels.recognize([symbol("XC704A", zxing.BarcodeFormat.Code128)[0]])
    assert result["fields"] == {"serial_numbers": "XC704A"}
    assert "barcode" not in result["candidates"]


def test_conflicting_unlabelled_symbols_require_choice(monkeypatch):
    monkeypatch.setattr(labels, "_ocr", lambda gray: "")
    result = labels.recognize([symbol("AB001")[0], symbol("CD002")[0]])
    assert not result["fields"].get("barcode")
    assert [r["value"] for r in result["candidates"]["barcode"]] == ["AB001", "CD002"]
    assert any("incerto" in message for message in result["warnings"])


def test_same_line_fields_and_preference_for_explicit_part_number(monkeypatch):
    text = "ACME P/N: SW-008 S/N: 000AB LOT: L150\nModel No.: X5\nProduct warranty will be void"
    monkeypatch.setattr(labels, "_ocr", lambda gray: text)
    data = labels.recognize([symbol("UNMARKED")[0]])
    assert data["fields"] == {"name": "X5", "model": "X5", "barcode": "SW-008",
                              "serial_numbers": "000AB", "batch_code": "L150"}


def test_noise_and_regulatory_numbers_are_not_prefilled(monkeypatch):
    monkeypatch.setattr(labels, "_ocr", lambda gray: "10086\nwww.example\nREGULATORY MODEL NUMBER\nX): AB- 100-20")
    data = labels.recognize([text_label()[0]])
    assert not data["fields"]
    assert data["candidates"]["model"][0]["value"] == "AB-100-20"
    assert any("normativo" in message for message in data["warnings"])


def test_unmarked_ocr_fragments_remain_optional(monkeypatch):
    monkeypatch.setattr(labels, "_ocr", lambda gray: "01FX-20\n123456")
    data = labels.recognize([text_label()[0]])
    assert "barcode" not in data["fields"]
    assert [r["value"] for r in data["candidates"]["barcode"]] == ["01FX-20"]


def test_isolated_light_sticker_is_straightened_and_enlarged():
    gray = np.zeros((720, 960), dtype=np.uint8)
    cv2.fillConvexPoly(gray, cv2.boxPoints(((500, 300), (300, 180), 12)).astype(np.int32), 255)
    original = gray.copy()
    cropped = labels._sticker(gray)
    assert np.array_equal(gray, original)
    assert cropped.shape[1] > 1000 and cropped.shape[0] > 600 and cropped.mean() > 245
    assert labels._sticker(np.full_like(gray, 255)) is None


def test_uncertain_model_suffix_keeps_alternatives_without_prefill(monkeypatch):
    monkeypatch.setattr(labels, "_ocr", lambda gray, **kwargs: "MDL: DR120SSD— 008280")
    result = labels.recognize([text_label()[0]])
    assert "model" not in result["fields"] and "name" not in result["fields"]
    assert [row["value"] for row in result["candidates"]["model"]] == ["DR120SSD", "DR120SSD— 008280"]


def test_unmarked_digit_fragment_is_not_a_confirmed_gtin(monkeypatch):
    monkeypatch.setattr(labels, "_ocr", lambda gray: "7 8000500310427!")
    result = labels.recognize([text_label()[0]])
    assert not result["fields"].get("barcode")
    assert result["candidates"]["barcode"][0]["value"] == "8000500310427"


def test_rejects_spurious_thin_upc_strip(monkeypatch):
    def point(x, y):
        return SimpleNamespace(x=x, y=y)
    position = SimpleNamespace(top_left=point(110, 150), top_right=point(510, 150),
                               bottom_left=point(110, 153), bottom_right=point(510, 153))
    false_reading = SimpleNamespace(position=position, format=zxing.BarcodeFormat.UPCE, text="0123456789012")
    monkeypatch.setattr(zxing, "read_barcodes", lambda *a, **kw: [false_reading])
    assert not labels._symbols(np.full((300, 640), 130, np.uint8))


def test_json_label_uses_named_fields_without_reinterpreting_their_values(monkeypatch):
    monkeypatch.setattr(labels, "_ocr", lambda gray: "")
    payload = ('{"name":"Switch SKU: text","brand":"LAB","part_number":"A-122",'
               '"model":"G5","batch_code":"0007","serial_number":"0012",'
               '"extra":"8000500310427","quantity":20,"ipn":true,"code":{"id":12}}')
    result = labels.recognize([symbol(payload)[0]])
    assert result["fields"] == {"name": "Switch SKU: text", "brand": "LAB", "barcode": "A-122",
                                "model": "G5", "batch_code": "0007", "serial_numbers": "0012"}
    assert len(result["candidates"]["barcode"]) == 1


def test_qr_url_product_fields_without_request(monkeypatch):
    monkeypatch.setattr(labels, "_ocr", lambda gray: "")
    monkeypatch.setattr(requests.Session, "request", MagicMock(side_effect=AssertionError()))
    url = "https://example.invalid/?product_name=Switch&part_number=X20&serial_number=001&lot=7"
    result = labels.recognize([symbol(url)[0]])
    assert result["fields"] == {"name": "Switch", "barcode": "X20", "serial_numbers": "001", "batch_code": "7"}


@pytest.mark.parametrize("turns", range(4))
def test_defocused_ean_from_multiple_profiles(monkeypatch, turns):
    code = zxing.create_barcode("8000500310427", zxing.BarcodeFormat.EAN13)
    bars = np.asarray(zxing.write_barcode_to_image(code, scale=5))
    frame = cv2.copyMakeBorder(bars, 65, 65, 90, 90, cv2.BORDER_CONSTANT, value=240)
    image = np.rot90(cv2.GaussianBlur(frame, (0, 0), 3.6), turns)
    monkeypatch.setattr(labels, "_ocr", lambda *args, **kwargs: "")
    result = labels.recognize([photo(image)[0]])
    assert result["fields"]["barcode"] == "8000500310427"
    assert "sezioni" in result["candidates"]["barcode"][0]["source"]
    assert any("Verifica le cifre" in w for w in result["warnings"])
    assert labels.reader_scan(photo(image)[0]) == (["8000500310427"], True)


def test_no_guess_from_noise_or_a_single_strip(monkeypatch):
    from app import blurred_ean
    assert not blurred_ean.recover(np.full((300, 500), 128, np.uint8))
    assert not blurred_ean.recover(np.random.default_rng(42).integers(256, size=(320, 680), dtype=np.uint8))
    rows = np.zeros((180, 640), np.uint8)
    monkeypatch.setattr(blurred_ean, "_regions", lambda gray: [rows])
    # Neither grid may count a strip twice, even if both pass the same two strips.
    evidence = iter(([["8000500310427"] * 3, ["8000500310427"]] + [[]] * 11) * 2)
    monkeypatch.setattr(blurred_ean, "_profile", lambda values, shifts: next(evidence))
    assert not blurred_ean.recover(rows)


def test_two_different_retail_codes_require_selection(monkeypatch):
    monkeypatch.setattr(labels, "_ocr", lambda *args, **kwargs: "")
    codes = ["8000500310427", "4006381333931"]
    result = labels.recognize([symbol(s, zxing.BarcodeFormat.EAN13)[0] for s in codes])
    assert "barcode" not in result["fields"]
    assert {c["value"] for c in result["candidates"]["barcode"]} == set(codes)


def test_model_identifiers_are_options_only(login, monkeypatch):
    client, headers = login()
    db.upsert_article(Article("AI123", "Originale"), quantity=3)
    monkeypatch.setattr(labels, "vision_enabled", lambda: True)
    monkeypatch.setattr(labels, "_ocr", lambda *args, **kwargs: "")
    proposed = dict(brand="NOVA", model="PRO", barcode="AI123", description="Switch",
                    batch_code="AX53", serial_numbers="007")
    monkeypatch.setattr(labels, "_vision", lambda images: dict(proposed, name="Product", quantity="99"))
    result = client.post("/api/articles/recognize", headers=headers, data={"photos": text_label(), "vision": "1"})
    assert result.status_code == 200 and result.cache_control.no_store
    data = result.json
    assert data["vision_status"] == "ok" and data["vision_proposals"] == proposed
    assert data["fields"] == {} and data["candidates"]["barcode"][0]["existing"] == "Originale"
    assert db.get_article("AI123")["quantity"] == 3


@pytest.mark.parametrize("timeout,seconds", [("invalid", 120), ("-30", 5), ("200", 180)])
def test_empty_vision_and_bounded_timeout(monkeypatch, timeout, seconds):
    monkeypatch.setenv("SO_LABEL_VISION_URL", "http://127.0.0.1:8080/v1/chat/completions")
    monkeypatch.setenv("SO_LABEL_VISION_MODEL", "test")
    monkeypatch.setenv("SO_LABEL_VISION_TIMEOUT", timeout)
    mock = MagicMock(return_value=SimpleNamespace(status_code=200, json=lambda: {
        "choices": [{"message": {"content": '{"name":"unknown","model":null,"barcode":"??","quantity":"1"}'}}]
    }))
    monkeypatch.setattr(requests, "post", mock)
    monkeypatch.setattr(labels, "_ocr", lambda *args, **kwargs: "SKU: ZX01")
    data = labels.recognize([text_label()[0]], use_vision=True)
    assert data["vision_status"] == "empty" and not data["vision_proposals"]
    assert data["fields"] == {"barcode": "ZX01"}
    assert mock.call_args.kwargs["timeout"] == (3, seconds)
    assert not mock.call_args.kwargs["allow_redirects"]


def test_soft_text_second_reading_is_review_only(monkeypatch):
    image = np.full((320, 940), 238, np.uint8)
    for i, line in enumerate(["Product: ROUTER", "Brand: NOVA", "SKU: ZX457", "Model: AX700"]):
        cv2.putText(image, line, (34, 75 + 70 * i), cv2.FONT_HERSHEY_SIMPLEX, 1.35, 22, 3, cv2.LINE_AA)
    image = cv2.GaussianBlur(image, (0, 0), 4.2)
    assert "ZX457" in labels._sharpened_text(image).replace(" ", "").upper()
    monkeypatch.setattr(labels, "_ocr", lambda *args, **kwargs: "")
    monkeypatch.setattr(labels, "_sharpened_text", lambda gray: "SKU: ZX457\nModel: AX700\nBrand: NOVA")
    result = labels.recognize([photo(image)[0]])
    assert not result["fields"]
    assert result["candidates"]["barcode"][0]["value"] == "ZX457"
    assert result["candidates"]["model"][0]["value"] == "AX700"
    assert "nitidezza" in result["candidates"]["brand"][0]["source"]


def test_retail_codes_secondary_price_and_similar_strengths():
    def ean(text, height):
        return SimpleNamespace(text=text, format=zxing.BarcodeFormat.EAN13), (0, 0, 300, height)
    book = ean("9784872348880", 50)
    price = ean("1920081045006", 60)
    assert labels._secondary_retail_code([price, book]) == price[0].text
    assert labels._secondary_retail_code([book, ean("8000500310427", 50)]) is None
