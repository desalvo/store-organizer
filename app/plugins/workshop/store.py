"""Bundled workshop modules. No user-supplied code or remote manifests."""

from datetime import date
from decimal import Decimal
import json
import re

from ... import db, maintenance, stock_codes
from ...database import execute, fetchone, fetchall, transaction
from ...i18n import tr

MODULES = {
    "voice": "Ricerca vocale",
    "speech": "Risposta parlata",
    "count": "Inventario guidato",
    "spec": "Ricerca parametrica",
    "semantic": "Ricerca semantica",
    "kits": "Kit e progetti",
    "use": "In uso",
    "orders": "Riordino intelligente",
    "loans": "Prestiti e rientri",
    "invoice": "Documenti di acquisto",
    "warranty": "Garanzie",
    "prices": "Confronto prezzi",
    "lights": "Trova il cassetto",
    "map": "Mappa del magazzino",
    "ar": "Magazzino AR",
    "mapper": "3D Mapper",
    "geometry": "Worker 3D integrato",
}
SEARCH = {"voice", "speech", "semantic", "spec"}
WRITERS = {"count", "kits", "invoice", "loans", "prices", "warranty", "orders"}


def schema():
    execute("""CREATE TABLE IF NOT EXISTS work_records (
        kind TEXT NOT NULL, ref TEXT NOT NULL, article TEXT NOT NULL DEFAULT '',
        payload TEXT NOT NULL, PRIMARY KEY(kind,ref))""")


def seed():
    for name in MODULES:
        execute(
            """INSERT INTO work_records(warehouse_id, kind,ref,payload) VALUES (:active_wh, 'module',:name,:value)
                   ON CONFLICT(warehouse_id,kind,ref) DO NOTHING""",
            dict(name=name, value=json.dumps("disabled")),
        )


def records(kind, article=None):
    rows = fetchall(
        """SELECT ref,payload FROM (SELECT * FROM work_records WHERE warehouse_id=:active_wh) work_records WHERE kind=:kind
                       AND (:allrows=1 OR article=:article) ORDER BY ref""",
        dict(kind=kind, article=article or "", allrows=int(article is None)),
    )
    return {r["ref"]: json.loads(r["payload"]) for r in rows}


def read(kind, ref, default=None):
    r = fetchone(
        "SELECT payload FROM (SELECT * FROM work_records WHERE warehouse_id=:active_wh) work_records WHERE kind=:kind AND ref=:ref", dict(kind=kind, ref=str(ref))
    )
    return json.loads(r["payload"]) if r else default


def put(kind, ref, value, article=""):
    execute(
        """INSERT INTO work_records(warehouse_id, kind,ref,article,payload) VALUES (:active_wh, :kind,:ref,:article,:value)
        ON CONFLICT(warehouse_id,kind,ref) DO UPDATE SET payload=EXCLUDED.payload,article=EXCLUDED.article""",
        dict(kind=kind, ref=str(ref), article=article, value=json.dumps(value, ensure_ascii=False)),
    )


def remove(kind, ref):
    execute("DELETE FROM work_records WHERE warehouse_id=:active_wh AND kind=:kind AND ref=:ref", dict(kind=kind, ref=str(ref)))


@transaction()
def change(name, op, confirm):
    from flask import abort

    maintenance.lock()
    state = read("module", name)
    target = {
        ("missing", "install"): "disabled",
        ("disabled", "enable"): "enabled",
        ("enabled", "disable"): "disabled",
        ("disabled", "remove"): "missing",
        ("enabled", "remove"): "missing",
    }.get((state, op))
    if name not in MODULES or not target or (op == "remove" and confirm != "1"):
        abort(400)
    if target != "enabled" and (
        (name == "kits" and records("hold")) or (name in {"loans", "use"} and records(name + "_active"))
    ):
        raise ValueError(tr("Chiudi prima prestiti o prenotazioni aperti."))
    if "enabled" in (state, target):
        put("activation", "work."+name, True)
    put("module", name, target)


def fail():
    raise ValueError(tr("Verifica i campi e la selezione."))


def stale():
    raise stock_codes.Conflict(tr("Dati cambiati o disponibilità insufficiente. Aggiorna la pagina."))


def clean(value, size=160, optional=False):
    s = (value or "").strip()
    if (not optional and not s) or len(s) > size or "\0" in s:
        fail()
    return s


def number(value, minimum=0, maximum=100000000):
    if not re.fullmatch(r"[0-9]{1,10}", str(value)) or not minimum <= int(value) <= maximum:
        fail()
    return int(value)


def price(value):
    s = str(value).strip().replace(",", ".")
    if not re.fullmatch(r"\d{1,9}(?:\.\d{1,6})?", s):
        fail()
    return Decimal(s)


def day(value):
    if not value or not re.fullmatch(r"\d{4}-\d\d-\d\d", value):
        fail()
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        fail()


def resolve(raw):
    found = stock_codes.matches(clean(raw), lots=False)
    if len(found) != 1:
        raise ValueError(tr("Codice assente o ambiguo. Controlla la scheda articolo."))
    return found[0]["barcode"]


def article(key, lock=False):
    if lock and not db._lock_stock(key):
        stale()
    row = db.get_article(key)
    if not row or row["barcode"] != key:
        stale()
    return row


def held(code):
    return sum(records("hold", code).values())


def check_stock(code, total):
    if total < held(code):
        raise stock_codes.Conflict(tr("Quantità prenotata per un progetto."))


def check_lent(code, numbers):
    if numbers and {s.casefold() for s in numbers}.intersection(
        x.casefold() for x in records("lent", code).values()
    ):
        raise stock_codes.Conflict(tr("Seriale in uso o in prestito."))


def check_identity(code):
    if (
        records("use_active", code)
        or records("loans_active", code)
        or fetchone(
            "SELECT ref FROM (SELECT * FROM work_records WHERE warehouse_id=:active_wh) work_records WHERE article=:code AND kind IN ('lent','hold')",
            dict(code=code),
        )
        or any(code in p["parts"] and p["status"] != "done" for p in records("project").values())
    ):
        stale()


def move_identity(old, new=None):
    check_identity(old)
    for kind in ("spec", "rule", "offers"):
        data = read(kind, old)
        if data is not None:
            if new:
                put(kind, new, data, new)
            remove(kind, old)
