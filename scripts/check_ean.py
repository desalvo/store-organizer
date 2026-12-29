"""Measure primary suggestions on the six complete EAN directories of ZXing's test corpus."""
import argparse
from pathlib import Path

from app.catalog import normalize_barcode
from app.labels import recognize


def run(root):
    correct = wrong = blank = 0
    for folder in ("ean13-1", "ean13-2", "ean13-3", "ean13-4", "ean13-5", "ean8-1"):
        images = sorted((root / folder).glob("*.png"))
        if not images:
            raise ValueError(f"No images in {folder}")
        hits = 0
        for path in images:
            expected = path.with_suffix(".txt").read_text().strip()
            with path.open("rb") as photo:
                response = recognize([photo])
            candidate = normalize_barcode(response["fields"].get("barcode", ""))
            if candidate == expected:
                correct += 1
                hits += 1
            else:
                wrong += int(bool(candidate))
                blank += int(not candidate)
                print(folder, path.name, expected, candidate or "unread", flush=True)
        print(folder, f"{hits}/{len(images)}", flush=True)
    total = correct + wrong + blank
    print(f"Primary codes: {correct}/{total} correct, {wrong} incorrect, {blank} unread")
    if total != 165:
        raise ValueError("Expected 165 image and text pairs. Check corpus revision.")
    if wrong or correct < 137:
        raise SystemExit("EAN regression: expected at least 137 matches and no incorrect primary code.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blackbox", type=Path)
    run(parser.parse_args().blackbox)
