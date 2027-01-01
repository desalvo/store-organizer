"""Purchase proposals, monitoring and per-item restocking."""

import csv
from collections import Counter
from datetime import timedelta
import io
import math
import os
import re
import subprocess  # nosec B404

from ... import db, maintenance, profiles
from ...database import fetchall, transaction
from ...i18n import tr
from .movement import today, lot
from .services import remote
from .store import article, clean, day, fail, held, number, price, put, read, records, resolve, stale


def currency(value):
    if not re.fullmatch(r"[A-Z]{3}", value or ""):
        fail()
    return value


def save_rule(f):
    code = article(f.get("code"), True)["barcode"]
    minimum = number(f.get("minimum"))
    put(
        "rule",
        code,
        dict(
            minimum=minimum,
            target=number(f.get("target"), minimum),
            pack=number(f.get("pack"), 1),
            lead=number(f.get("lead")),
            ordered=number(f.get("ordered")),
            url=profiles.purchase_link(f.get("url", "")),
        ),
        code,
    )


def orders():
    history = fetchall(
        """SELECT barcode,quantity,reason FROM (SELECT * FROM inventory_history WHERE warehouse_id=:active_wh) inventory_history
        WHERE created_at>=:since ORDER BY id""",
        dict(since=str(maintenance.now().date() - timedelta(days=30))),
    )
    last = {}
    usage = Counter()
    for row in history:
        code = row["barcode"]
        if row["reason"] not in ("use", "loans", "return", "eliminazione", "rettifica"):
            usage[code] += max(0, last.get(code, 0) - row["quantity"])
        last[code] = row["quantity"]
    for code, rule in records("rule").items():
        item = db.get_article(code)
        if not item:
            continue
        free = item["quantity"] - held(code)
        rate = usage[code] / 30
        limit = rule["minimum"] + math.ceil(rule["lead"] * rate)
        total = free + rule["ordered"]
        needed = max(limit + 1, rule["target"]) - total if total <= limit else 0
        amount = math.ceil(needed / rule["pack"]) * rule["pack"]
        yield dict(
            rule,
            code=code,
            name=item["name"],
            free=free,
            amount=amount,
            days=math.floor(free / rate) if rate else "—",
            kind="orders",
            due="",
        )


def alerts(enabled):
    result = []
    if "orders" in enabled:
        result.extend(r for r in orders() if r["amount"])
    for kind, key, days in (("warranty", "warranty", 30), ("loans", "loans_active", 7)):
        if kind in enabled:
            threshold = str(maintenance.now().date() + timedelta(days=days))
            for r in records(key).values():
                if r["due"] <= threshold and not r.get("closed"):
                    result.append(
                        dict(
                            kind=kind,
                            code=r["code"],
                            name=r["name"],
                            amount=r.get("qty", 1),
                            due=r["due"],
                        )
                    )
    return result


def offer(data):
    code = article(data.get("code"), True)["barcode"]
    item = dict(
        supplier=clean(data.get("supplier")),
        price=str(price(data.get("price"))),
        currency=currency(data.get("currency")),
        url=profiles.purchase_link(data.get("url", "")),
        date=today(),
    )
    history = read("offers", code, [])
    if (
        not history
        or item not in history
        or next(
            (
                o
                for o in reversed(history)
                if (o["supplier"], o["currency"]) == (item["supplier"], item["currency"])
            ),
            None,
        )
        != item
    ):
        put("offers", code, history + [item], code)


def refresh():
    result = remote(
        "PRICE", json=dict(codes=[r["barcode"] for r in fetchall("SELECT barcode FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) articles")])
    )
    rows = result.get("offers")
    if not isinstance(rows, list) or len(rows) > 5000:
        fail()
    with transaction():
        maintenance.lock()
        if read("module", "prices") != "enabled":
            stale()
        for r in rows:
            if not isinstance(r, dict) or not all(isinstance(v, str) for v in r.values()):
                fail()
            offer(r)


def compare(code):
    history = read("offers", code, [])
    latest = {(o["currency"], o["supplier"]): o for o in history}
    return sorted(latest.values(), key=lambda o: (o["currency"], price(o["price"]))), history[::-1]


def warranty(f):
    b = lot(f.get("lot"), f.get("revision"))
    put(
        "warranty",
        str(b["id"]),
        dict(
            code=b["article_barcode"],
            name=b["article_name"],
            due=day(f.get("due")),
            url=profiles.purchase_link(f.get("url", "")),
            note=clean(f.get("note"), 500, True),
        ),
        b["article_barcode"],
    )


def extract(upload):
    raw = upload.read(6000001)
    if not raw or len(raw) > 6000000:
        fail()

    def run(cmd, data):
        try:
            return subprocess.run(  # nosec B603
                cmd,
                input=data,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                check=True,
                timeout=18,
            ).stdout
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError(tr("Documento non leggibile.")) from exc

    if raw.startswith(b"%PDF"):
        text = run(["/usr/bin/pdftotext", "-layout", "-f", "1", "-l", "5", "-", "-"], raw).decode(
            "utf-8", "replace"
        )
        if not text.strip():
            raw = run(["/usr/bin/pdftoppm", "-scale-to", "2200", "-singlefile", "-png", "-"], raw)
    elif raw.startswith((b"\xff\xd8", b"\x89PNG")):
        text = ""
    else:
        text = raw.decode("utf-8-sig")
    if not text.strip():
        text = run(
            [
                "/usr/bin/tesseract",
                "stdin",
                "stdout",
                "-l",
                os.getenv("SO_OCR_LANG", "ita+eng"),
                "--psm",
                "6",
            ],
            raw,
        ).decode("utf-8", "replace")
    return clean(text, 128000)


def suggest(text):
    proposals = []
    for line in text.splitlines()[:500]:
        match = re.fullmatch(
            r"\s*([\w./-]+)[;\t ]+(\d{1,7})[;\t ]+(\d+(?:[.,]\d+)?)(?:[;\t ]+([\w./-]+))?\s*", line
        )
        if match:
            proposals.append(";".join(v or "" for v in match.groups()))
    return "\n".join(proposals)


def receive(form):
    label = clean(form.get("reference"))
    ref = label.casefold()
    if read("receipt", ref):
        raise ValueError(tr("Documento già registrato."))
    data = clean(form.get("lines"), 64000)
    lines = list(csv.reader(io.StringIO(data), delimiter=";"))
    if not 1 <= len(lines) <= 200:
        fail()
    planned = []
    for row in lines:
        if len(row) not in (3, 4):
            fail()
        planned.append(
            (
                resolve(row[0]),
                number(row[1].strip(), 1),
                str(price(row[2])),
                clean(row[3], 120, True) if len(row) == 4 else "",
            )
        )
    for code in sorted({p[0] for p in planned}):
        article(code, True)
    batches = []
    for code, qty, unit, tag in planned:
        b = db.create_article_batch(
            code,
            qty,
            day(form.get("date")),
            batch_code=tag,
            notes=label,
            purchase_unit_price=unit,
            purchase_currency=currency(form.get("currency")),
            location_id=form.get("location", ""),
            purchase_url=form.get("url", ""),
        )
        batches.append(b["id"])
    put("receipt", ref, dict(label=label, ids=batches, date=today()))
    return label
