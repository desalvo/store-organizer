"""Measure primary suggestions on the ArteLab Medium Barcode 1D photographs.

See docs/RC.md for the source, attribution and the fixed development split.
Uses a local, pinned archive. No network access, extraction or vision service.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import hashlib
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import cv2

from app.catalog import normalize_barcode
from app.labels import recognize

SHA256 = "8824737b3345932bd00185cda97ba6a6e2d39756347a88e18c76b4a14c6b9749"


def score(pair):
    archive, name = pair
    cv2.setNumThreads(1)
    with ZipFile(archive) as source:
        expected = source.read(name + ".txt").decode().strip()
        image = source.read(name)
    result = recognize([BytesIO(image)])
    if not expected:
        return name.split("/")[1], "unlabelled"
    candidate = normalize_barcode(result["fields"].get("barcode", ""))
    outcome = "correct" if candidate == expected else "wrong" if candidate else "blank"
    return name.split("/")[1], outcome


def select(archive, split):
    with archive.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != SHA256:
            raise ValueError("Unexpected archive. Use the original ArteLab ZIP linked in docs/RC.md.")
    with ZipFile(archive) as source:
        names = sorted(n for n in source.namelist() if n.lower().endswith(".jpg"))
    if Counter(n.split("/")[1] for n in names) != {"Dataset1": 215, "Dataset2": 215}:
        raise ValueError("Expected 215 pairs in each series")
    return [n for i, n in enumerate(names) if split == "all" or (i % 5 == 0) == (split == "dev")]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--split", choices=("dev", "test", "all"), default="test")
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=2)
    parser.add_argument("--check", action="store_true", help="Enforce full-corpus quality targets")
    args = parser.parse_args()
    if args.check and args.split != "all":
        parser.error("--check requires --split all")
    names = select(args.archive, args.split)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        counts = Counter()
        for i, pair in enumerate(pool.map(score, ((args.archive, name) for name in names)), 1):
            counts[pair] += 1
            if i % 50 == 0:
                print(f"{i}/{len(names)}", flush=True)
    for group in ("Dataset1", "Dataset2"):
        print(group, *(f"{key}={counts[group, key]}" for key in ("correct", "wrong", "blank", "unlabelled")))

    if args.check:
        for group, floor in (("Dataset1", 195), ("Dataset2", 135)):
            if counts[group, "correct"] < floor or counts[group, "wrong"]:
                raise SystemExit(f"{group} regression. Expected at least {floor} correct and zero wrong.")


if __name__ == "__main__":
    main()
