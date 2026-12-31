from __future__ import annotations

import re
from urllib.parse import parse_qs, urlparse

from .catalog import normalize_barcode

GTIN_RE = re.compile(r"\b(\d{8}|\d{12,14})\b")


def is_valid_gtin(value: str) -> bool:
    code = normalize_barcode(value)
    if not code.isascii() or not code.isdigit() or len(code) not in {8, 12, 13, 14}:
        return False
    digits = [int(ch) for ch in code]
    check_digit = digits[-1]
    body = digits[:-1]
    total = 0
    weight = 3
    for digit in reversed(body):
        total += digit * weight
        weight = 1 if weight == 3 else 3
    return ((10 - (total % 10)) % 10) == check_digit


def extract_gtins(value: str, limit: int = 10) -> list[str]:
    found: list[str] = []
    for match in GTIN_RE.finditer(value or ""):
        candidate = normalize_barcode(match.group(1))
        if candidate and candidate not in found and is_valid_gtin(candidate):
            found.append(candidate)
            if len(found) >= limit:
                break
    return found


def parse_code_payload(value: str) -> dict[str, str]:
    """Parse barcode or QR payload text.

    QR scanners normally submit decoded text. This function extracts GTIN, EAN,
    UPC or ISBN values from plain strings, URL query parameters or arbitrary QR
    payloads. Extract Amazon product IDs locally, without following a scanned URL.
    """
    raw = (value or "").strip()
    if not raw:
        return {"type": "empty", "value": "", "raw": raw}

    normalized = normalize_barcode(raw)
    if normalized.isdigit() and len(normalized) in {8, 12, 13, 14} and is_valid_gtin(normalized):
        return {"type": "barcode", "value": normalized, "raw": raw}

    try:
        parsed = urlparse(raw)
    except ValueError:
        return {"type":"qr_text", "value":raw, "raw":raw}
    asin = None
    if parsed.hostname in {"www.amazon.it","amazon.it","m.amazon.it","www.amazon.com","amazon.com",
                            "www.amazon.de","www.amazon.co.uk","www.amazon.fr","www.amazon.es"}:
        asin = re.search(r"/(?:dp|gp/product|gp/aw/d)/([a-z0-9]{10})(?:/|$)",parsed.path,re.I)
    elif not parsed.scheme:
        asin = re.fullmatch(r"(?:ASIN[ :]+)?(B[A-Z0-9]{9})",raw,re.I)
    if asin:
        code = asin.group(1).upper()
        return {"type":"asin","value":code,"raw":code}
    gs1 = re.search(r"(?:^|/)01/([^/]+)(?:/|$)",parsed.path) if parsed.netloc else re.match(r"^\(01\)(\d{14})",raw)
    if gs1:
        gtin = gs1.group(1)
        if gtin.isdigit() and is_valid_gtin(gtin):
            return {"type":"barcode", "value":gtin, "raw":raw}
        return {"type":"qr_text", "value":raw, "raw":raw}
    if parsed.scheme and parsed.netloc:
        query = parse_qs(parsed.query)
        for key in ("barcode", "ean", "upc", "gtin", "isbn"):
            if query.get(key):
                candidate = normalize_barcode(query[key][0])
                if candidate and candidate.isdigit() and len(candidate) in {8, 12, 13, 14} and is_valid_gtin(candidate):
                    return {"type": "barcode", "value": candidate, "raw": raw}
        gtin = _extract_gtin(raw)
        if gtin:
            return {"type": "barcode", "value": gtin, "raw": raw}
        return {"type": "qr_url", "value": raw, "raw": raw}

    gtin = _extract_gtin(raw)
    if gtin:
        return {"type": "barcode", "value": gtin, "raw": raw}

    return {"type": "qr_text", "value": raw, "raw": raw}


def _extract_gtin(value: str) -> str:
    gtins = extract_gtins(value, limit=1)
    return gtins[0] if gtins else ""
