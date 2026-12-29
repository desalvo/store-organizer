"""Run from the repository root with python -m scripts.check_labels."""
from io import BytesIO

import cv2
import numpy as np
import zxingcpp as zx

from app.catalog import normalize_barcode
from app.labels import recognize


def samples():
    cases = (
        ("SKU: AB-423", "Prodotto: Cavo Ethernet", "Marca: LAB", "Modello: Cat6"),
        ("P/N: XN-207", "Product: Power Supply", "Brand: EXAMPLE", "Model: ATX"),
        ("Codice articolo: ZT-625", "Nome: Modulo ottico", "Marca: LAB", "Lotto: 2457"),
    )
    for code, name, brand, detail in cases:
        image = np.full((410, 1280, 3), 255, np.uint8)
        for i, line in enumerate((name, brand, code, detail)):
            cv2.putText(image, line, (28, 80 + 95 * i), cv2.FONT_HERSHEY_SIMPLEX,
                        1.65, (0, 0, 0), 3, cv2.LINE_AA)
        for angle in (0, -5, 7):
            transform = cv2.getRotationMatrix2D((640, 205), angle, .85)
            sample = cv2.warpAffine(image, transform, (1280, 410), borderValue=(255, 255, 255))
            yield "OCR", angle, sample, code.split(": ")[1]
    for content, kind in (
        ("8000500310427", zx.BarcodeFormat.EAN13),
        ("AB-423", zx.BarcodeFormat.Code128),
        ("https://example.invalid/?sku=XN-207", zx.BarcodeFormat.QRCode),
        ("ABC882", zx.BarcodeFormat.DataMatrix),
    ):
        code = zx.create_barcode(content, kind)
        image = np.asarray(zx.write_barcode_to_image(code, scale=7))
        for angle in (0, 90, 180):
            yield str(kind), angle, np.rot90(image, angle // 90), content.split("=")[-1]


def main():
    failures = 0
    count = 0
    for kind, angle, sample, expected in samples():
        encoded = cv2.imencode(".jpg", sample, [cv2.IMWRITE_JPEG_QUALITY, 85])[1]
        fields = recognize([BytesIO(encoded.tobytes())])["fields"]
        actual = fields.get("barcode", "")
        success = normalize_barcode(expected) == normalize_barcode(actual)
        failures += int(not success)
        count += 1
        print(kind, angle, expected, actual, "OK" if success else "CHECK")
    print(f"Correct primary product codes on synthetic labels: {count - failures}/{count}")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
