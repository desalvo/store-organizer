from base64 import b64decode
from io import BytesIO
import re
from struct import unpack_from

import cairocffi as cairo
from zipfile import ZipFile

import cv2
import numpy as np
import pytest
import zxingcpp as zx

from app import db, locations
from app.catalog import Article
from app.label_print import PROFILES, Label, Stock, export, render, png

API = "/api/print-labels"


def decode(raw):
    image = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_GRAYSCALE)
    assert image.min() == 0 and image.max() == 255
    result = zx.read_barcode(image)
    assert result is not None
    return image, result.text


@pytest.mark.parametrize("printer", PROFILES)
def test_presets_roundtrip(printer):
    label = Label("location", "3ab401ef"*4, "Scaffale 3", "Deposito / A")
    for w, h, *_ in PROFILES[printer]["sizes"]:
        for symbol in ("qr", "dm"):
            stock = Stock.parse(dict(printer=printer, width=w, height=h, symbol=symbol))
            page = render(label, stock)
            image, payload = decode(png(page, stock))
            assert payload == label.payload(symbol)
            assert image.shape[::-1] == stock.size
            margin = stock.dots(stock.margin)
            assert image[:margin].min() == image[:, :margin].min() == 255
            assert image[-margin:].min() == image[:, -margin:].min() == 255


@pytest.mark.parametrize("symbol", ("qr", "dm", "128"))
def test_export_read_back_and_permissions(login, app, symbol):
    db.upsert_article(Article("TEST42", "Modulo relè", brand="Fabbrica"), quantity=3)
    place = locations.save(locations.fields("A3", "Deposito"))
    batch = db.create_article_batch("TEST42", 2, batch_code="LAB")
    db.upsert_user("etich", "Etichette", "", "local", "demo", role="reader", warehouse_ids=[1])
    client, headers = login("etich", "demo")
    assert app.test_client().get("/print-labels").status_code == 302
    assert client.post(API, data={"item": "article:TEST42"}).status_code == 400
    for kind, key, path in (("article", "TEST42", "/articles/TEST42"),
                            ("location", place["uid"], "/locations/"+place["uid"]),
                            ("batch", str(batch["id"]), f"/batches/{batch['id']}")):
        item = kind + ":" + key
        assert b"Esporta etichetta" in client.get(path).data
        assert client.get("/print-labels", query_string=dict(item=item)).status_code == 200
        assert item in [x["item"] for x in client.get(API+"/search?kind="+kind).json]
        options = dict(symbol=symbol, item=item)
        if symbol == "128" and kind == "location":
            options.update(printer="zebra", width=101.6, height=152.4)
        response = client.post(API, headers=headers, data=options)
        assert response.status_code == 200, response.data[:120]
        assert response.mimetype == "image/png" and response.cache_control.no_store
        preview = client.post(API, headers=headers, data=dict(options, format="preview")).json
        assert b64decode(preview["image"].split(",")[1]) == response.data
        image, payload = decode(response.data)
        assert preview["payload"] == payload
        if "width" not in options:
            assert image.shape == (720, 1200)
            assert preview["size"] == [1200, 720] and preview["png_dpi"] == 609
            assert np.any((image > 0) & (image < 255))
            assert unpack_from(">IIB", response.data, response.data.index(b"pHYs")+4) == (23976, 23976, 1)
        choices = client.post("/api/reader", headers=headers, data={"photo": (BytesIO(response.data),"e.png")})
        assert choices.json["choices"] == [payload]
        result = client.post("/api/reader", headers=headers, data={"code":payload})
        assert result.json["target"] == path
    assert db.get_article("TEST42")["quantity"] == 5


def test_print_job_and_pdf_dimensions(login):
    client, headers = login()
    db.upsert_article(Article("X1", "Unità"))
    db.upsert_article(Article("X2", "Secondo"))
    data = dict(item=["article:X2", "article:X1"], copies="2", width=49.5, height=29.4, flip="1")
    zip_response = client.post(API, data=data, headers=headers)
    assert zip_response.mimetype == "application/zip"
    with ZipFile(BytesIO(zip_response.data)) as archive:
        assert [decode(archive.read(k))[1] for k in archive.namelist()] == ["SOA:X2"]*2+["SOA:X1"]*2
    pdf = client.post(API, data=dict(data, format="pdf"), headers=headers)
    assert pdf.mimetype == "application/pdf" and pdf.data.startswith(b"%PDF-")
    boxes = re.findall(rb"/MediaBox\s*\[\s*0 0 ([\d.]+) ([\d.]+)", pdf.data)
    assert len(boxes) == 4
    for w, h in boxes:
        assert (float(w)*25.4/72, float(h)*25.4/72) == pytest.approx((49.5,29.4), abs=.001)


def test_zpl_bands_restore_exact_pixels_and_do_not_embed_commands():
    label = Label("article", "UNIT42", "A^XZ~JA", "Test")
    stock = Stock.parse(dict(printer="zebra", width=101.6, height=152.4, dpi=300, flip="1"))
    zpl, _, ext = export([label], stock, 3, "zpl")
    assert ext == "zpl" and zpl.startswith(b"^XA^PW1200^LL1800") and zpl.endswith(b"^PQ3^XZ\n")
    assert b"~JA" not in zpl and zpl.count(b"^XZ") == 1
    rows = []
    for y, length, count, stride, encoded in re.findall(
            rb"\^FO0,(\d+)\^GFA,(\d+),(\d+),(\d+),([A-F0-9]+)\^FS", zpl):
        raw = bytes.fromhex(encoded.decode())
        assert len(raw) == int(length) == int(count) <= 99999
        assert int(y) == sum(len(r) for r in rows) and int(stride) == 150
        rows.append(np.unpackbits(np.frombuffer(raw,np.uint8)).reshape(-1,1200))
    assert len(rows) > 1
    assert np.array_equal(np.vstack(rows), render(label, stock))


def test_reject_invalid_or_stale_job_and_dense_bars(login):
    client, headers = login()
    db.upsert_article(Article("T1", "Prova"))
    for override in (dict(item="article:missing"),dict(item="batch:9x"),dict(copies="0"),
                     dict(copies=51),dict(printer="x"),dict(width="nan"),dict(height="-4"),
                     dict(width=80),dict(margin=12),dict(dpi=300),dict(symbol="raw"),
                     dict(format="zpl"),dict(format="txt"),dict(format="preview", copies="2"),
                     dict(printer="other", width=160, height=210, dpi=600, copies=5)):
        data = {"item":"article:T1", **override}
        result = client.post(API, headers=headers, data=data)
        assert result.status_code == 400 and result.json["error"]
    old = locations.save(locations.fields("Test"))
    with pytest.raises(ValueError, match="denso"):
        render(Label("location",old["uid"],"Test",""), Stock.parse(dict(symbol="128")))
    locations.remove(old["uid"])
    locations.save(locations.fields(old["uid"]))
    for code in ("STORE-ORGANIZER-LOCATION:"+old["uid"],"SOA:Missing","SOB:555"):
        assert client.post("/api/reader",headers=headers,data={"code":code,"mode":"intake"}).status_code==404


@pytest.mark.parametrize("printer,dpi,w,h,symbol,flip,scale", [
    ("b3s", 203, 50, 30, "qr", "0", 3),
    ("niimbot", 203, 14, 40, "dm", "1", 3),
    ("brother", 300, 29, 90, "128", "0", 2),
    ("dymo", 300, 36, 89, "qr", "1", 2),
    ("zebra", 600, 40, 30, "dm", "1", 1),
    ("other", 180, 50, 50, "qr", "0", 4),
])
def test_hd_preserves_solid_native_modules(printer, dpi, w, h, symbol, flip, scale):
    label = Label("article", "ABC12", "Unità di controllo", "ABC12", "Serie 8")
    stock = Stock.parse(dict(printer=printer, width=w, height=h, dpi=dpi, symbol=symbol, flip=flip))
    raw, _, _ = export([label], stock, 1, "png")
    image, payload = decode(raw)
    assert payload == label.payload(symbol)
    assert image.shape[::-1] == tuple(s * scale for s in stock.size)
    ppm = round(dpi * scale / .0254)
    assert unpack_from(">IIB", raw, raw.index(b"pHYs")+4) == (ppm, ppm, 1)
    assert np.any((image > 0) & (image < 255))
    # Compare every pixel of the decoded symbol's bounding box with the print grid.
    native = render(label, stock)
    box = zx.read_barcode(image).position
    corners = [box.top_left, box.top_right, box.bottom_left, box.bottom_right]
    x, y = min(p.x for p in corners), min(p.y for p in corners)
    right, bottom = max(p.x for p in corners), max(p.y for p in corners)
    assert right > x and bottom > y
    enlarged = np.repeat(np.repeat(~native, scale, axis=0), scale, axis=1)
    assert np.array_equal(image[y:bottom, x:right], enlarged[y:bottom, x:right] * 255)


@pytest.mark.parametrize("symbol,width,height", [("qr", 50, 30), ("dm", 40, 40), ("128", 60, 40)])
@pytest.mark.parametrize("hd", [False, True])
def test_caption_wraps_every_field_without_clipping(monkeypatch, symbol, width, height, hd):
    label = Label("article", "T24", "Alimentatore stabilizzato per sistemi di automazione "
                  "industriale con protezione contro sovratensione e cortocircuito "
                  "per l’installazione in quadri elettrici e unità di controllo",
                  "ABCDEF0123456789"*3, "Magazzino centrale / Scaffale dodici / Ripiano alto")
    stock = Stock.parse(dict(symbol=symbol, width=width, height=height))
    lines = []
    show = cairo.Context.show_text

    def capture(ctx, line):
        x, y = ctx.get_current_point()
        xb, yb, w, h, *_ = ctx.text_extents(line)
        assert -.01 <= x+xb and x+xb+w <= stock.size[0]-2*stock.dots(stock.margin)+.01
        assert -.01 <= y+yb and y+yb+h <= stock.size[1]-2*stock.dots(stock.margin)+.01
        if lines:
            assert lines[-1][1] <= y+yb
        if line != "ARTICOLO":
            lines.append((line, y+yb+h))
        return show(ctx, line)

    monkeypatch.setattr(cairo.Context, "show_text", capture)
    render(label, stock, high_resolution=hd)
    assert len(lines) >= 5
    output = "".join(line for line, _ in lines)
    assert output.replace(" ", "") == (label.title+label.reference+label.detail).replace(" ", "")
    if symbol == "qr":
        assert " ".join(line for line, _ in lines).startswith(label.title)


def test_overfull_caption_does_not_silently_truncate():
    label = Label("article", "T24", "Circuito " * 500, "T24")
    with pytest.raises(ValueError, match="stampa leggibile"):
        export([label], Stock.parse(dict(width=30, height=20)), 1, "png")
