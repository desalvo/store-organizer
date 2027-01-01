"""Read the selected inventory again for review and under lock for confirmation."""
import re

from . import db, locations, stock_codes
from .database import warehouse_id
from .database import database_backend, fetchone, fetchall
from .i18n import tr
from .inventree_inventory import fingerprint
from .stock_codes import Conflict


def _check_selection(values):
    if not 1 <= len(values) <= 200 or len(set(values)) != len(values):
        raise ValueError(tr("Seleziona da 1 a 200 voci diverse."))


def _key(value):
    if not isinstance(value, str) or not value.isalnum() or len(value) > 256:
        raise ValueError(tr("Codice articolo non valido."))
    return value


def _article(key, categories):
    row = fetchone("SELECT name FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) articles WHERE barcode=:key", {"key": key})
    if not row:
        raise Conflict(tr("Scheda assente o eliminata. Aggiorna la selezione."))
    ids = db.get_article_category_ids(key)
    if any(c not in categories for c in ids):
        raise Conflict(tr("La categoria è cambiata. Selezionala di nuovo."))
    paths = [categories[c]["path"] for c in ids]
    return dict(barcode=key, name=row["name"], previous=ids, before=paths,
                revision=fingerprint([warehouse_id(), key, row["name"], ids, paths]))


def _lot(bid):
    batch = db.get_article_batch(bid)
    if not batch or batch["quantity"] <= 0:
        raise Conflict(tr("Il lotto è cambiato. Ricontrolla quantità e seriali."))
    return dict(id=bid, barcode=batch["article_barcode"], name=batch["article_name"],
                code=batch["batch_code"], date=batch["batch_date"], available=batch["quantity"],
                origin=batch["location_id"] or "", location=batch["location"],
                serials=stock_codes.lines(batch["serial_numbers"]),
                revision=fingerprint([db.batch_state(batch), batch["article_barcode"],
                                      batch["article_name"], batch["location"]]))


def prepare(action, kind, selected):
    """Expand article selections to individual lots. Direct lot selections stay scoped."""
    _check_selection(selected)
    if action == "categories" and kind == "article":
        categories = {c["id"]: c for c in db.list_categories()}
        return dict(entries=[_article(_key(key), categories) for key in selected],
                    categories=list(categories.values()))
    if action != "transfer" or kind not in ("article", "lot"):
        raise ValueError(tr("Selezione non valida."))
    ids, empty = [], []
    if kind == "article":
        for key in selected:
            rows = fetchall("""SELECT id FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches WHERE article_barcode=:key
                              AND quantity>0 ORDER BY id LIMIT 201""", {"key": _key(key)})
            if not rows:
                empty.append(key)
            ids.extend(r["id"] for r in rows)
            if len(ids) > 200:
                break
    else:
        for value in selected:
            if not re.fullmatch(r"[1-9]\d{0,9}", value) or int(value) > 2147483647:
                raise ValueError(tr("Selezione non valida."))
            ids.append(int(value))
    if not ids:
        raise ValueError(tr("Nessuna giacenza disponibile per la selezione."))
    _check_selection(ids)
    return dict(entries=[_lot(bid) for bid in ids], empty=empty)


def _categories(body, items):
    mode = body.get("mode")
    values = body.get("categories")
    if mode not in ("add", "replace", "remove") or not isinstance(values, list) or not values or not all(
            type(cid) is int and cid > 0 for cid in values):
        raise ValueError(tr("Seleziona categorie valide."))
    categories = {c["id"]: c for c in db.list_categories()}
    chosen = set(values)
    if not chosen <= categories.keys():
        raise Conflict(tr("La categoria è cambiata. Selezionala di nuovo."))
    default = next((cid for cid, c in categories.items()
                    if not c["parent_id"] and c["name"] == "Senza categoria"), None)
    if default in chosen and (len(chosen) > 1 or mode == "add"):
        raise ValueError(tr("Per togliere tutte le categorie scegli Sostituisci e solo Senza categoria."))
    result = []
    for item in items:
        row = _article(item["barcode"], categories)
        if item.get("revision") != row["revision"]:
            raise Conflict(tr("Le categorie sono cambiate. Controlla la scheda e riprova."))
        previous = set(row["previous"])
        wanted = {"add": (previous | chosen) - {default}, "remove": previous - chosen,
                  "replace": chosen}[mode]
        if not wanted:
            if not default:
                raise ValueError(tr("Ogni articolo deve conservare almeno una categoria."))
            wanted = {default}
        ids = sorted(wanted)
        result.append(dict(row, ids=ids, after=[categories[i]["path"] for i in ids]))
    if all(r["ids"] == r["previous"] for r in result):
        raise ValueError(tr("Le categorie scelte non modificano nessun articolo."))
    return dict(action="categories", mode=mode, rows=result)


def _transfers(body, items, lock):
    uid, code = body.get("destination"), body.get("scan", "")
    if (not isinstance(uid, str) or not re.fullmatch("[a-f0-9]{32}", uid)
            or not isinstance(code, str)):
        raise ValueError(tr("Seleziona un’ubicazione dall’elenco."))
    place = locations.get(uid, lock=lock)
    if not place or (code and locations.destination(code.strip(), "")["uid"] != uid):
        raise Conflict(tr("La destinazione è cambiata. Ripeti la scansione."))
    if lock and database_backend() == "postgresql":
        # A concurrent shelf rename can also change the displayed origin.
        fetchall("SELECT id FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches WHERE id=ANY(:ids) ORDER BY id FOR UPDATE",
                 {"ids": [item["id"] for item in items]})
    rows = []
    for item in items:
        row = _lot(item["id"])
        if item.get("revision") != row["revision"] or item["barcode"] != row["barcode"]:
            raise Conflict(tr("Il lotto è cambiato. Ricontrolla quantità e seriali."))
        qty, selected = item.get("amount"), item.get("serials")
        if row["origin"] == uid:
            raise ValueError(tr("Il lotto #{} è già a destinazione. Deselezionalo per continuare.", row["id"]))
        if (type(qty) is not int or not 1 <= qty <= row["available"] or not isinstance(selected, list)
                or not all(isinstance(s, str) for s in selected)):
            raise ValueError(tr("Quantità o seriali non validi per il lotto #{}.", row["id"]))
        if qty == row["available"]:
            if selected and sorted(selected) != sorted(row["serials"]):
                raise ValueError(tr("Quantità o seriali non validi per il lotto #{}.", row["id"]))
            selected = row["serials"]
        else:
            db.check_transfer_serials(row["serials"], selected, qty, row["available"])
        rows.append(dict(row, amount=qty, moved=selected, remaining=row["available"]-qty))
    return dict(action="transfer", destination=uid, label=place["label"], rows=rows,
                total=sum(r["amount"] for r in rows))


def plan(body, *, lock=False):
    items = body.get("items")
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        raise ValueError(tr("Selezione non valida."))
    keys = [_key(i.get("barcode")) for i in items]
    action = body.get("action")
    if action == "categories":
        _check_selection(keys)
        if lock:
            db._lock_categories()
    elif action == "transfer":
        if not all(type(i.get("id")) is int and 0 < i["id"] <= 2147483647 for i in items):
            raise ValueError(tr("Selezione non valida."))
        _check_selection([i["id"] for i in items])
    else:
        raise ValueError(tr("Selezione non valida."))
    if lock:
        # Match dispatch's order even if two operators picked the rows in reverse.
        for key in sorted(set(keys)):
            if not db._lock_stock(key):
                raise Conflict(tr("Scheda assente o eliminata. Aggiorna la selezione."))
    if action == "categories":
        return _categories(body, items)
    return _transfers(body, items, lock)
