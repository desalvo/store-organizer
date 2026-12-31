"""Render inventory labels once at printer resolution, preserving whole barcode modules."""
from dataclasses import dataclass
from struct import pack
from zlib import compress, crc32
from io import BytesIO
from math import ceil
from zipfile import ZipFile

import numpy as np
import cairocffi as cairo
import zxingcpp as zx
from .i18n import tr


STANDARD = [(50, 30), (32, 19), (40, 20), (40, 30), (50, 25), (50, 40), (58, 40),
            (60, 40), (70, 50), (80, 50), (100, 50), (100, 100), (100, 150),
            (101.6, 152.4, "4 × 6″")]
PROFILES = {
    "b3s": dict(name="NIIMBOT B3S", dpi=[203], widths=[25, 75], margin=1.5,
                sizes=[(50, 30), (30, 20), (40, 20), (40, 30), (40, 40), (50, 20),
                       (50, 40), (50, 50), (60, 30), (60, 40), (70, 40), (70, 50)]),
    "niimbot": dict(name="NIIMBOT · altri modelli", dpi=[203, 300], widths=[12, 108], margin=1,
                    sizes=[(40, 30), (12, 40), (14, 30), (14, 40), (15, 50), (30, 20),
                           (40, 20), (50, 30), (50, 50), (60, 40)]),
    "brother": dict(name="Brother QL · serie DK", dpi=[300], widths=[12, 102], margin=2,
                    sizes=[(29, 90, "DK-11201"), (62, 100, "DK-11202"), (38, 90, "DK-11208"),
                           (29, 62, "DK-11209"), (23, 23, "DK-11221"), (102, 152, "DK-11241"),
                           (62, 40, "DK-22205 · continuo")]),
    "dymo": dict(name="DYMO LabelWriter", dpi=[300], widths=[12, 102], margin=2,
                 sizes=[(28, 89), (36, 89), (25, 54), (32, 57), (54, 101), (102, 210)]),
    "zebra": dict(name="Zebra e compatibili ZPL", dpi=[203, 300, 600], widths=[12, 112],
                  margin=2, sizes=STANDARD),
    "other": dict(name="Universale · rotoli e driver", dpi=[203, 300, 600, 180], widths=[12, 160],
                  margin=2, sizes=STANDARD + [(58, 60, "Continuo"), (80, 80, "Continuo")]),
}
SYMBOLS = {"qr": zx.QRCode, "dm": zx.DataMatrix, "128": zx.Code128}


@dataclass(frozen=True)
class Stock:
    printer: str
    width: float
    height: float
    dpi: int
    margin: float
    symbol: str
    flip: bool

    @classmethod
    def parse(cls, values):
        name = values.get("printer", "b3s")
        profile = PROFILES.get(name)
        symbol = values.get("symbol", "qr")
        if not profile or symbol not in SYMBOLS:
            raise ValueError(tr("Scegli una stampante e un codice disponibili."))
        try:
            w, h, m = (float(values.get(k, default)) for k, default in
                       (("width", 50), ("height", 30), ("margin", profile["margin"])))
            dpi = int(values.get("dpi", profile["dpi"][0]))
        except (ValueError, OverflowError):
            raise ValueError(tr("Controlla le misure e la risoluzione.")) from None
        low, high = profile["widths"]
        if not low <= w <= high or not 12 <= h <= 220 or not 0.5 <= m <= 10 or min(w, h)-2*m < 9:
            raise ValueError(tr('Larghezza da {} a {} mm, lunghezza da 12 a 220 mm. Usa margini da 0,5 a 10 mm e lascia almeno 9 mm utili.', low, high))
        if dpi not in profile["dpi"]:
            raise ValueError(tr("Risoluzione non prevista dal profilo."))
        return cls(name, w, h, dpi, m, symbol, values.get("flip") == "1")

    def dots(self, mm):
        return round(mm * self.dpi / 25.4)

    @property
    def size(self):
        return self.dots(self.width), self.dots(self.height)


@dataclass(frozen=True)
class Label:
    kind: str
    key: str
    title: str
    reference: str
    detail: str = ""
    image_url: str = ""

    def payload(self, symbol):
        if self.kind == "article":
            if symbol == "128" and self.key.isascii():
                return self.key
            return "SOA:" + self.key
        if self.kind == "batch":
            return ("SOB:" if symbol == "128" else "STORE-ORGANIZER-BATCH:") + self.key
        if symbol == "128":
            # Use Code Set C for the numeric portion of the 128-bit location ID.
            return "SOL:" + str(int(self.key, 16))
        return "STORE-ORGANIZER-LOCATION:" + self.key


def _line(draw, text, box, bold=False):
    """Fit the caption without ever shrinking the machine-readable code."""
    left, top, width, height = box
    text = " ".join(str(text or "").replace("\x00", "").split())[:160]
    if not text:
        return
    draw.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL,
                          cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    size = min(height*.84, width*.24)
    draw.set_font_size(size)
    minimum = min(size, max(9, size*.40))
    size = max(minimum, min(size, size*width/max(draw.text_extents(text)[4], 1)))
    draw.set_font_size(size)
    # Hinting can round glyphs up even after fitting by the measured advance.
    while size > minimum and draw.text_extents(text)[4] > width:
        size = max(minimum, size*.95)
        draw.set_font_size(size)
    if draw.text_extents(text)[4] > width:
        lo, hi = 0, len(text)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if draw.text_extents(text[:mid] + "…")[4] <= width:
                lo = mid
            else:
                hi = mid-1
        text = text[:lo] + "…"
    xb, yb, _, line_height, _, _ = draw.text_extents(text)
    draw.move_to(left-xb, top + (height-line_height)/2 - yb)
    draw.show_text(text)


def render(label, stock):
    payload = label.payload(stock.symbol)
    if len(payload) > 256 or (stock.symbol == "128" and not payload.isascii()):
        raise ValueError(tr("Il codice non è rappresentabile. Prova QR o Data Matrix con un formato più grande."))
    try:
        code = zx.create_barcode(payload, SYMBOLS[stock.symbol])
        modules = np.asarray(zx.write_barcode_to_image(code, scale=1, add_quiet_zones=True))
    except (ValueError, RuntimeError) as exc:
        raise ValueError(tr("Codice non rappresentabile. Cambia simbologia.")) from exc
    # Always compose along the long edge, then rotate back into physical feed coordinates.
    w, h = sorted(stock.size, reverse=True)
    margin = stock.dots(stock.margin)
    w, h = w - 2*margin, h - 2*margin
    surface = cairo.ImageSurface(cairo.FORMAT_A8, w, h)
    draw = cairo.Context(surface)
    draw.set_source_rgba(0, 0, 0, 1)
    rows, cols = modules.shape
    linear = stock.symbol == "128"
    if linear:
        scale = w // cols
        sw, sh = cols * scale, int(h * .55)
        x, y = (w-sw)//2, h-sh
        _line(draw, label.title, (0, 0, w, int(h*.23)), True)
        _line(draw, label.reference, (0, int(h*.23), w, int(h*.19)))
    else:
        square = w < h * 1.24
        scale = min((int(h*.70) if square else h) // rows,
                    (w if square else int(w*.52)) // cols)
        sw, sh = cols*scale, rows*scale
        if square:
            x, y = (w-sw)//2, 0
            _line(draw, label.title, (0, sh, w, (h-sh)//2), True)
            _line(draw, label.reference, (0, (h+sh)//2, w, (h-sh)//2))
        else:
            x, y = 0, (h-sh)//2
            left = sw + stock.dots(.7)
            width = w-left
            tag = {"article": "ARTICOLO", "location": "UBICAZIONE", "batch": "LOTTO"}[label.kind]
            area = min(h, int(width*1.1))
            top = (h-area)//2
            _line(draw, tag, (left, top, width, int(area*.15)))
            draw.rectangle(left, top+int(area*.19), width, max(1, stock.dots(.18)))
            draw.fill()
            _line(draw, label.title, (left, top+int(area*.23), width, int(area*.29)), True)
            _line(draw, label.reference, (left, top+int(area*.55), width, int(area*.23)), True)
            _line(draw, label.detail, (left, top+int(area*.81), width, int(area*.18)))
    if scale < max(2, ceil(stock.dpi * .18 / 25.4)):
        raise ValueError(tr("Codice troppo denso per questo rotolo. Scegli un formato più grande, "
                         "riduci il margine o prova Data Matrix."))
    surface.flush()
    ink = np.frombuffer(surface.get_data(), np.uint8).reshape(h, surface.get_stride())[:, :w]
    page = np.zeros((h+2*margin, w+2*margin), dtype=bool)
    page[margin:margin+h, margin:margin+w] = ink >= 128
    symbol = modules[:1] if linear else modules
    pixels = np.repeat(np.repeat(symbol == 0, scale, axis=1), sh if linear else scale, axis=0)
    page[margin+y:margin+y+sh, margin+x:margin+x+sw] = pixels
    if stock.width < stock.height:
        page = np.rot90(page)
    if stock.flip:
        page = np.rot90(page, 2)
    return page


def png(page, stock):
    """1-bit grayscale PNG with explicit pixels per metre for print software."""
    def chunk(name, data):
        return pack(">I", len(data)) + name + data + pack(">I", crc32(name+data))

    h, w = page.shape
    ppm = round(stock.dpi / .0254)
    packed = np.packbits(~page, axis=1)
    # Filter type zero precedes each row.
    rows = np.pad(packed, ((0, 0), (1, 0))).tobytes()
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", pack(">IIBBBBB", w, h, 1, 0, 0, 0, 0))
            + chunk(b"pHYs", pack(">IIB", ppm, ppm, 1)) + chunk(b"IDAT", compress(rows))
            + chunk(b"IEND", b""))


def _pdf(pages, stock, copies, out):
    width, height = stock.width * 72 / 25.4, stock.height * 72 / 25.4
    pdf = cairo.PDFSurface(out, width, height)
    pdf.restrict_to_version(cairo.PDF_VERSION_1_4)
    ctx = cairo.Context(pdf)
    w, h = stock.size
    ctx.scale(width / w, height / h)
    for page in pages:
        # Lossless black and white pixels with no interpolation between modules.
        data = np.empty((h, w, 4), dtype=np.uint8)
        data[:] = np.logical_not(page)[:, :, None]
        data *= 255
        source = cairo.ImageSurface.create_for_data(data, cairo.FORMAT_RGB24, w, h, w*4)
        ctx.set_source_surface(source)
        ctx.get_source().set_filter(cairo.FILTER_NEAREST)
        for _ in range(copies):
            ctx.paint()
            ctx.show_page()
    pdf.finish()


def _zpl(page, copies):
    # Raster only. Never interpolate untrusted label text into a printer language.
    height, width = page.shape
    stride = (width + 7) // 8
    raw = np.packbits(page, axis=1).tobytes()
    commands = [f"^XA^PW{width}^LL{height}^LH0,0"]
    step = (99999 // stride) * stride
    for offset in range(0, len(raw), step):
        data = raw[offset:offset+step]
        commands.append(f"^FO0,{offset//stride}^GFA,{len(data)},{len(data)},{stride},{data.hex().upper()}^FS")
    commands.append(f"^PQ{copies}^XZ\n")
    return "\n".join(commands).encode("ascii")


def export(labels, stock, copies, fmt):
    count = len(labels) * copies
    w, h = stock.size
    if not 1 <= count <= 50 or copies < 1 or count*w*h > 40_000_000:
        raise ValueError(tr("Riduci il numero di etichette o le copie. Limite di 50 pagine e 40 megapixel."))
    if fmt == "zpl" and stock.printer != "zebra":
        raise ValueError(tr("Seleziona un profilo ZPL compatibile."))
    if fmt not in ("pdf", "png", "zpl"):
        raise ValueError(tr("Formato non disponibile."))
    pages = [render(label, stock) for label in labels]
    out = BytesIO()
    if fmt == "zpl":
        return b"".join(_zpl(page, copies) for page in pages), "application/octet-stream", "zpl"
    if fmt == "pdf":
        _pdf(pages, stock, copies, out)
        return out.getvalue(), "application/pdf", "pdf"
    if count == 1:
        return png(pages[0], stock), "image/png", "png"
    with ZipFile(out, "w") as archive:
        for index, page in enumerate(pages):
            data = png(page, stock)
            for copy in range(copies):
                archive.writestr(f"etichetta-{index*copies+copy+1:02}.png", data)
    return out.getvalue(), "application/zip", "zip"
