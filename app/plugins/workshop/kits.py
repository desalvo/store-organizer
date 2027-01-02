"""CSV/KiCad bills of materials, inventory reservations and picking."""

import csv
from collections import Counter
from decimal import Decimal
import io
from uuid import uuid4

from ... import db, stock_codes
from ...inventree_inventory import fingerprint
from ...i18n import tr
from .movement import issue, revision, today
from .store import article, clean, fail, held, number, price, put, read, remove, resolve, stale


def parse(text):
    text = clean(text.lstrip("\ufeff"), 128000)
    sep = max((";", "\t", ","), key=text.splitlines()[0].count)
    rows = list(csv.reader(io.StringIO(text), delimiter=sep))
    header = [h.strip().lower().replace(" ", "") for h in rows[0]]
    keys = ("barcode", "codice", "mpn", "partnumber", "pn", "manufacturerpartnumber", "sku", "value")
    units = ("qty", "quantity", "quantità", "quantita", "count", "qte", "#quantity")
    key = next((header.index(k) for k in keys if k in header), None)
    qty = next((header.index(k) for k in units if k in header), None)
    if key is not None and qty is not None:
        rows.pop(0)
    else:
        key, qty = 0, 1
    parts = Counter()
    if len(rows) > 500:
        fail()
    for row in rows:
        if not row:
            continue
        if max(key, qty) >= len(row):
            fail()
        try:
            code = resolve(row[key])
        except ValueError as exc:
            raise ValueError(f"{exc} · {row[key][:70]}") from exc
        parts[code] += number(row[qty].strip(), 1, 100000)
    if not parts:
        fail()
    return dict(parts)


def calculate(ref, project):
    totals = Counter()
    missing_prices = False
    parts = []
    picks = []
    for code, per in project["parts"].items():
        item = db.get_article(code)
        if not item:
            stale()
        own = read("hold", ref + ":" + code, 0)
        free = item["quantity"] - held(code) + own
        needed = per * project["units"]
        parts.append(
            dict(
                code=code,
                name=item["name"],
                per=per,
                needed=needed,
                free=free,
                missing=max(needed - free, 0),
                reserved=own,
                alternatives=project["alternatives"].get(code, []),
            )
        )
        rest = needed
        for b in sorted(item["batches"], key=lambda x: (x["batch_date"] or "", x["id"])):
            if not b["quantity"]:
                continue
            take = min(b["quantity"], rest)
            rest -= take
            if take:
                try:
                    totals[b["purchase_currency"] or item["currency"] or "EUR"] += take * price(
                        b["purchase_unit_price"] or item["price"]
                    )
                except ValueError:
                    missing_prices = True
            picks.append(
                dict(
                    code=code,
                    name=item["name"],
                    qty=take,
                    location=b["location"],
                    id=b["id"],
                    available=b["quantity"],
                    serials=stock_codes.lines(b["serial_numbers"]),
                    rev=revision(b),
                )
            )
        missing_prices |= rest > 0
    return dict(
        parts=parts,
        capacity=min(p["free"] // p["per"] for p in parts),
        costs={
            k: dict(total=str(v), unit=str(round(v / Decimal(project["units"]), 4)))
            for k, v in totals.items()
        },
        incomplete=missing_prices,
        picks=sorted(picks, key=lambda p: (p["location"], p["code"], p["id"])),
    )


def create(form, text, actor):
    ref = uuid4().hex
    parts = parse(text)
    alternatives = {}
    for line in form.get("alternatives", "").strip().splitlines():
        pair = line.split(";")
        if len(pair) != 2:
            fail()
        original, replacement = map(resolve, pair)
        if original not in parts or replacement == original:
            fail()
        alternatives.setdefault(original, []).append(replacement)
    from .contacts import resolve as destination
    contact, name = destination(form, "name")
    put(
        "project",
        ref,
        dict(
            name=name,
            contact=contact,
            actor=actor,
            date=today(),
            parts=parts,
            units=number(form.get("units"), 1, 10000),
            alternatives=alternatives,
            status="draft",
        ),
    )
    return ref


def change(form, actor):
    ref = clean(form.get("ref"))
    project = read("project", ref)
    action = form.get("action")
    if not project or fingerprint(project) != form.get("revision") or project["status"] == "done":
        stale()
    for code in sorted(project["parts"]):
        article(code, True)
    if action == "delete" and project["status"] == "draft":
        remove("project", ref)
        return ""
    if action == "reserve" and project["status"] == "draft":
        for code, qty in project["parts"].items():
            needed = qty * project["units"]
            if article(code)["quantity"] - held(code) < needed:
                stale()
            put("hold", ref + ":" + code, needed, code)
        project["status"] = "held"
    elif action in {"release", "consume"} and project["status"] == "held":
        for code in project["parts"]:
            remove("hold", ref + ":" + code)
        project["status"] = "draft"
        if action == "consume":
            plan = calculate(ref, project)
            selected = Counter()
            lines = []
            for row in plan["picks"]:
                bid = str(row["id"])
                qty = number(form.get("qty_" + bid, "0"), 0, row["available"])
                if not qty:
                    continue
                if row["rev"] != form.get("rev_" + bid):
                    stale()
                serials = form.getlist("serial_" + bid)
                issue(db.get_article_batch(row["id"]), qty, serials)
                selected[row["code"]] += qty
                lines.append(
                    dict(id=bid, code=row["code"], qty=qty, serials=serials, location=row["location"])
                )
            if dict(selected) != {p["code"]: p["needed"] for p in plan["parts"]}:
                raise ValueError(tr("Il prelievo deve corrispondere alla distinta."))
            project.update(status="done", lines=lines, closed=today(), operator=actor)
    else:
        stale()
    put("project", ref, project)
    return ref
