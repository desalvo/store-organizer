"""Physical counts, tools in service and loans. All mutations run in a write transaction."""

from uuid import uuid4

from ... import db, locations, maintenance, stock_codes
from ...database import fetchall, execute
from ...inventree_inventory import fingerprint
from ...i18n import tr
from .store import article, clean, day, fail, number, put, read, remove, stale


def today():
    return maintenance.now().date().isoformat()


def revision(batch):
    return fingerprint([batch["article_barcode"], db.batch_state(batch), batch["location"]])


def lot(bid, expected):
    batch = db.get_article_batch(number(bid, 1, 2147483647))
    if not batch:
        stale()
    article(batch["article_barcode"], True)
    batch = db.get_article_batch(batch["id"])
    if not batch or revision(batch) != expected:
        stale()
    return batch


def issue(batch, qty, serials, reason="consumo"):
    if not 0 < qty <= batch["quantity"]:
        stale()
    db.check_transfer_serials(
        stock_codes.lines(batch["serial_numbers"]), serials, qty, batch["quantity"]
    )
    db.update_article_batch(
        batch["id"],
        batch["quantity"] - qty,
        batch["batch_date"],
        removed_serials=serials,
        expected=db.batch_state(batch),
        reason=reason,
    )


def assign(kind, form, actor):
    b = lot(form.get("lot"), form.get("revision"))
    code = b["article_barcode"]
    qty = number(form.get("qty"), 1)
    selected = form.getlist("serial")
    due = day(form.get("due")) if kind == "loans" else ""
    if due and due < today():
        fail()
    from .contacts import resolve
    contact, owner = resolve(form)
    issue(b, qty, selected, kind)
    uid = uuid4().hex
    source = {
        k: b[k]
        for k in (
            "batch_code",
            "batch_date",
            "purchase_unit_price",
            "purchase_currency",
            "notes",
            "purchase_url",
            "transfer_path",
            "offer_data",
            "id",
            "location",
        )
    }
    data = dict(
        code=code,
        name=b["article_name"],
        qty=qty,
        serials=selected,
        start=today(),
        due=due,
        actor=actor,
        owner=owner,
        contact=contact,
        source=source,
    )
    put(kind + "_active", uid, data, code)
    for i, serial in enumerate(selected):
        put("lent", uid + ":" + str(i), serial, code)
    put(kind + "_log", uuid4().hex, dict(data, returned=False), code)
    return code


def receive(kind, form, actor):
    ref = form.get("ref")
    entry = read(kind + "_active", ref)
    if not entry or form.get("revision") != fingerprint(entry):
        stale()
    code = entry["code"]
    article(code, True)
    dest = clean(form.get("location"))
    qty = number(form.get("qty"), 1, entry["qty"])
    selected = form.getlist("serial")
    db.check_transfer_serials(entry["serials"], selected, qty, entry["qty"])
    src = entry["source"]
    for i in range(len(entry["serials"])):
        remove("lent", ref + ":" + str(i))
    b = db.create_article_batch(
        code,
        qty,
        src["batch_date"],
        "\n".join(selected),
        src["notes"],
        src["batch_code"],
        src["purchase_unit_price"],
        purchase_currency=src["purchase_currency"],
        location_id=dest,
        purchase_url=src["purchase_url"],
    )
    execute(
        "UPDATE article_batches SET transfer_path=:path, offer_data=:offer WHERE warehouse_id=:active_wh AND id=:bid",
        dict(
            path=(src["transfer_path"] or "") + str(src["id"]) + " ",
            offer=src["offer_data"],
            bid=b["id"],
        ),
    )
    put(
        kind + "_log",
        uuid4().hex,
        dict(entry, qty=qty, serials=selected, returned=today(), destination=b["location"], actor=actor),
        code,
    )
    entry["qty"] -= qty
    entry["serials"] = [s for s in entry["serials"] if s not in selected]
    if entry["qty"]:
        put(kind + "_active", ref, entry, code)
        for i, serial in enumerate(entry["serials"]):
            put("lent", ref + ":" + str(i), serial, code)
    else:
        remove(kind + "_active", ref)
    return code


def snapshot(uid):
    return {
        str(b["id"]): dict(
            code=b["article_barcode"],
            name=b["name"],
            tag=b["batch_code"],
            expected=b["quantity"],
            serials=stock_codes.lines(b["serial_numbers"]),
            rev=revision(b),
        )
        for b in fetchall(
            """SELECT b.*, a.name FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) b JOIN (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) a
            ON a.barcode=b.article_barcode WHERE b.location_id=:uid AND b.quantity>0 ORDER BY b.id""",
            dict(uid=uid),
        )
    }


def count_op(form, actor):
    action = form.get("action")
    ref = clean(form.get("ref"))
    state = read("count", ref)
    if (
        not state
        or state["actor"] != actor
        or state["closed"]
        or fingerprint(state) != form.get("revision")
    ):
        stale()
    if action == "cancel":
        remove("count", ref)
        return ""
    rows = state["rows"]
    for bid, row in rows.items():
        raw = form.get("qty_" + bid, "").strip()
        row["qty"] = number(raw) if raw else None
        row["out"] = form.getlist("out_" + bid)
        seen = form.getlist("seen_" + bid)
        if (
            len(seen) != len(set(seen))
            or not set(seen).issubset(row["serials"])
            or set(seen).intersection(row["out"])
            or len(seen) > (row["qty"] or 0)
        ):
            fail()
        row["seen"] = seen
    state["notes"] = clean(form.get("notes"), 2000, True)
    if action == "finish":
        if any(row["qty"] is None for row in rows.values()):
            raise ValueError(tr("Completa la conta. Indica zero per i lotti assenti."))
        for code in sorted({r["code"] for r in rows.values()}):
            article(code, True)
        place = locations.get(state["uid"], lock=True)
        if not place or place["label"] != state["label"]:
            stale()
        current = snapshot(state["uid"])
        if {k: r["rev"] for k, r in rows.items()} != {k: r["rev"] for k, r in current.items()}:
            stale()
        # Apply gains first to avoid transient shortages for reserved components.
        for bid, row in sorted(rows.items(), key=lambda x: x[1]["expected"] - x[1]["qty"]):
            b = db.get_article_batch(int(bid))
            if row["qty"] != row["expected"] or row["out"]:
                db.update_article_batch(
                    b["id"],
                    row["qty"],
                    b["batch_date"],
                    removed_serials=row["out"],
                    expected=db.batch_state(b),
                    reason="rettifica",
                )
        state["closed"] = today()
    elif action != "save":
        fail()
    put("count", ref, state)
    return ref


def start(form, actor):
    scan = form.get("scan", "").strip()
    uid = locations.destination(scan, "")["uid"] if scan else clean(form.get("location"))
    place = locations.get(uid)
    if not place:
        fail()
    ref = uuid4().hex
    put(
        "count",
        ref,
        dict(
            actor=actor,
            uid=uid,
            label=place["label"],
            date=today(),
            rows=snapshot(uid),
            closed="",
            notes="",
        ),
    )
    return ref
