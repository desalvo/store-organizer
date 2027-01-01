"""Render print rasters and high-resolution PNGs, preserving whole barcode modules."""
from dataclasses import dataclass
from struct import pack
from unicodedata import normalize
from zlib import compressobj, crc32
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

    @property
    def png_scale(self):
        # At least 600 dpi, with an integer number of pixels per printer dot.
        return ceil(600 / self.dpi)

    @property
    def png_size(self):
        return tuple(v * self.png_scale for v in self.size)

    @property
    def png_dpi(self):
        return self.dpi * self.png_scale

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


def _font(draw, size, bold):
    draw.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL,
                          cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    draw.set_font_size(size)


def _wrap(draw, text, width):
    """Measure ink, wrap on spaces, and split only tokens wider than a whole row."""
    line = ""
    for word in text.split():
        candidate = f"{line} {word}" if line else word
        if draw.text_extents(candidate)[2] <= width:
            line = candidate
            continue
        if line:
            yield line
        while draw.text_extents(word)[2] > width:
            low, high = 0, len(word)
            while low + 1 < high:
                mid = (low + high) // 2
                if draw.text_extents(word[:mid])[2] <= width:
                    low = mid
                else:
                    high = mid
            if not low:
                yield None
                return
            # Avoid a one-character last line and keep natural segment boundaries.
            split = low
            if len(word) - low < low // 2 and draw.text_extents(word[len(word)//2:])[2] <= width:
                split = (len(word) + 1) // 2
            end = max((i + 1 for i in range(low * 2 // 3, low) if word[i] in "-/."), default=split)
            yield word[:end]
            word = word[end:]
        line = word
    if line:
        yield line


def _caption(draw, label, box, dpi, with_tag):
    """Fit complete paragraphs together, sharing the available height between fields."""
    left, top, width, height = box
    mm = dpi / 25.4
    minimum = max(6, .85 * mm)
    fields = [normalize("NFC", " ".join(str(t or "").replace("\0", "").split()))
              for t in (label.title, label.reference, label.detail)]
    error = "Testo troppo lungo per una stampa leggibile. Scegli un formato più grande o riduci i margini."
    if sum(map(len, fields)) > width * height / (minimum * minimum * .12):
        raise ValueError(tr(error))

    def layout(size, available):
        lines = []
        used = 0
        for index, (text, ratio) in enumerate(zip(fields, (1, .80, .72))):
            if not text:
                continue
            bold = index == 0
            font = max(minimum, size * ratio)
            _font(draw, font, bold)
            # A small adjustment can keep a product code or long word intact.
            widest = max(draw.text_extents(word)[2] for word in text.split())
            if width < widest <= width * 1.15:
                font = max(minimum, font * (width - .1) / widest)
                _font(draw, font, bold)
            if lines:
                used += size * .20
            for line in _wrap(draw, text, width):
                if line is None:
                    return None
                xb, yb, _, ink_h, _, _ = draw.text_extents(line)
                # Constant baseline spacing, with extra room for tall accented glyphs.
                ascent = max(-yb, font * .78)
                descent = max(yb + ink_h, font * .20)
                lines.append((line, font, bold, left - xb, used + ascent))
                used += ascent + descent + font * .10
                if used > available:
                    return None
        return lines, used

    tag = {"article": "ARTICOLO", "location": "UBICAZIONE", "batch": "LOTTO"}[label.kind]
    tag_size = min(mm * 2.2, height * .11)
    _font(draw, tag_size, False)
    header = tag_size * 1.85
    # A decorative heading should never crowd out the inventory data.
    if (with_tag and tag_size >= minimum and draw.text_extents(tag)[2] <= width
            and layout(mm * 1.75, height - header) is not None):
        _font(draw, tag_size, False)
        draw.move_to(left, top + tag_size * .82)
        draw.show_text(tag)
        draw.rectangle(left, top + tag_size * 1.16, width, max(1, mm * .16))
        draw.fill()
        top += header
        height -= header

    low, high = minimum, min(height, mm * 5)
    best = layout(low, height)
    if best is None:
        raise ValueError(tr(error))
    while high - low > .05:
        mid = (low + high) / 2
        trial = layout(mid, height)
        if trial is None:
            high = mid
        else:
            best, low = trial, mid
    lines, used = best
    for line, font, bold, x, baseline in lines:
        _font(draw, font, bold)
        draw.move_to(x, top + (height - used) / 2 + baseline)
        draw.show_text(line)


def render(label, stock, *, high_resolution=False):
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
    # Compute symbol density at the physical printer resolution, even for HD PNGs.
    rows, cols = modules.shape
    linear = stock.symbol == "128"
    square = w < h * 1.24
    gap = stock.dots(.7)
    if linear:
        scale = w // cols
        sw, sh = cols * scale, int(h * .55)
        x, y = (w-sw)//2, h-sh
        box = (0, 0, w, y-gap)
    else:
        scale = min((int(h*.70) if square else h) // rows,
                    (w if square else int(w*.52)) // cols)
        sw, sh = cols*scale, rows*scale
        if square:
            x, y = (w-sw)//2, 0
            box = (0, sh+gap, w, h-sh-gap)
        else:
            x, y = 0, (h-sh)//2
            box = (sw+gap, 0, w-sw-gap, h)
    if scale < max(2, ceil(stock.dpi * .18 / 25.4)):
        raise ValueError(tr("Codice troppo denso per questo rotolo. Scegli un formato più grande, "
                            "riduci il margine o prova Data Matrix."))

    factor = stock.png_scale if high_resolution else 1
    surface = cairo.ImageSurface(cairo.FORMAT_A8, w*factor, h*factor)
    draw = cairo.Context(surface)
    draw.scale(factor, factor)
    options = cairo.FontOptions()
    options.set_antialias(cairo.ANTIALIAS_GRAY)
    options.set_hint_metrics(cairo.HINT_METRICS_OFF)
    options.set_hint_style(cairo.HINT_STYLE_NONE)
    draw.set_font_options(options)
    _caption(draw, label, box, stock.dpi, not linear and not square)
    surface.flush()
    ink = np.frombuffer(surface.get_data(), np.uint8).reshape(h*factor, surface.get_stride())[:, :w*factor]
    page = np.zeros(((h+2*margin)*factor, (w+2*margin)*factor),
                    dtype=np.uint8 if high_resolution else bool)
    m = margin * factor
    page[m:m+h*factor, m:m+w*factor] = ink if high_resolution else ink >= 128
    # Write modules as solid rectangles, without any text smoothing or interpolation.
    symbol = modules[:1] if linear else modules
    region = page[m+y*factor:m+(y+sh)*factor, m+x*factor:m+(x+sw)*factor]
    blocks = region.reshape(len(symbol), (sh if linear else scale)*factor, cols, scale*factor)
    blocks[:] = (255-symbol if high_resolution else symbol == 0)[:, None, :, None]
    if stock.width < stock.height:
        page = np.rot90(page)
    if stock.flip:
        page = np.rot90(page, 2)
    return page


def png(page, stock):
    """Grayscale PNG with explicit pixels per metre for print software."""
    def chunk(name, data):
        return pack(">I", len(data)) + name + data + pack(">I", crc32(name+data))

    h, w = page.shape
    hd = page.dtype == np.uint8
    ppm = round((stock.png_dpi if hd else stock.dpi) / .0254)
    encoder = compressobj()
    compressed = BytesIO()
    for start in range(0, h, 128):
        part = ~page[start:start+128]
        if not hd:
            part = np.packbits(part, axis=1)
        # Filter type zero precedes each row.
        compressed.write(encoder.compress(np.pad(part, ((0, 0), (1, 0))).tobytes()))
    compressed.write(encoder.flush())
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", pack(">IIBBBBB", w, h, 8 if hd else 1, 0, 0, 0, 0))
            + chunk(b"pHYs", pack(">IIB", ppm, ppm, 1)) + chunk(b"IDAT", compressed.getvalue())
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
    pages = (render(label, stock, high_resolution=fmt == "png") for label in labels)
    out = BytesIO()
    if fmt == "zpl":
        return b"".join(_zpl(page, copies) for page in pages), "application/octet-stream", "zpl"
    if fmt == "pdf":
        _pdf(pages, stock, copies, out)
        return out.getvalue(), "application/pdf", "pdf"
    if count == 1:
        return png(next(pages), stock), "image/png", "png"
    with ZipFile(out, "w") as archive:
        for index, page in enumerate(pages):
            data = png(page, stock)
            for copy in range(copies):
                archive.writestr(f"etichetta-{index*copies+copy+1:02}.png", data)
    return out.getvalue(), "application/zip", "zip"
