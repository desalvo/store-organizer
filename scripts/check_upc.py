"""Evaluate all UPC-A and UPC-E photographs in the pinned ZXing corpus."""
import argparse
from collections import Counter
from pathlib import Path

from app.catalog import normalize_barcode
from app.code_utils import is_valid_gtin
from app.labels import recognize


def expected_gtin(code, compressed):
    """Expand the manufacturer and item digits of a printed UPC-E for comparison."""
    if compressed:
        if len(code) != 8 or not code.isdigit() or code[0] not in "01":
            raise ValueError("Invalid UPC-E annotation")
        head, digits, tail, check = code[0], code[1:6], code[6], code[7]
        if tail in "012":
            body = digits[:2] + tail + "0000" + digits[2:]
        elif tail == "3":
            body = digits[:3] + "00000" + digits[3:]
        elif tail == "4":
            body = digits[:4] + "00000" + digits[4:]
        else:
            body = digits + "0000" + tail
        code = head + body + check
    if len(code) != 12 or not is_valid_gtin(code):
        raise ValueError("Invalid UPC annotation")
    return code.zfill(14)


def run(root):
    for series, folders, expected_count in (("upca", 6, 167), ("upce", 3, 55)):
        counts = Counter()
        for i in range(1, folders + 1):
            for path in sorted((root / f"{series}-{i}").glob("*.png")):
                expected = expected_gtin(path.with_suffix(".txt").read_text().strip(), series == "upce")
                with path.open("rb") as photo:
                    data = recognize([photo])
                code = normalize_barcode(data["fields"].get("barcode", ""))
                match = len(code) in (12, 13, 14) and code.zfill(14) == expected
                counts["correct" if match else "wrong" if code else "blank"] += 1
        if sum(counts.values()) != expected_count:
            raise ValueError("Unexpected corpus size")
        print(series, *(f"{key}={counts[key]}" for key in ("correct", "wrong", "blank")), flush=True)
        floor = 126 if series == "upca" else 46
        if counts["wrong"] or counts["correct"] < floor:
            raise SystemExit(f"{series} regression. Expected at least {floor} correct and zero wrong.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blackbox", type=Path)
    run(parser.parse_args().blackbox)
