"""Local identifiers and serial validation. Stored codes stay printable and keep leading zeros."""
import json

from .catalog import normalize_barcode
from .database import execute, fetchall
from .i18n import tr


class Conflict(ValueError):
    """Report a rejected inventory write after its transaction has rolled back."""


def save(barcode, data):
    if not any(k in data for k in ("item_barcode", "pn_barcode")):
        return
    values = {"barcode": barcode}
    for key in ("item_barcode", "pn_barcode"):
        value = data.get(key)
        if value is not None:
            if not isinstance(value, str) or len(value.strip()) > 160 or not value.strip().isprintable():
                raise Conflict(tr("Inserisci un solo codice per campo, fino a 160 caratteri."))
            value = value.strip()
        values[key] = value
    execute("""UPDATE articles SET item_barcode=coalesce(:item_barcode,item_barcode),
               pn_barcode=coalesce(:pn_barcode,pn_barcode) WHERE warehouse_id=:active_wh AND barcode=:barcode""", values)


def _identifiers(row):
    yield "Codice principale", row["barcode"]
    yield "Barcode articolo", row["item_barcode"]
    yield "Barcode PN", row["pn_barcode"]
    shared = json.loads(row["shared_data"] or "{}")
    yield "Codice prodotto", shared.get("code")
    yield from shared.get("ids", {}).items()
    source = json.loads(row["inventree_data"] or "{}")
    for field in ("product_code", "ipn"):
        yield "Codice InvenTree", source.get(field)
    for identifier in source.get("identifiers", []):
        yield "Identificativo InvenTree", identifier
    for alias in source.get("aliases", []):
        yield "Codice precedente", alias
    for field in ("manufacturers", "suppliers"):
        for record in source.get(field, []):
            yield "PN / SKU", record.get("code")


def matches(value, parsed="", *, lots=True):
    """One result per owner. Do not privilege a primary over someone else's PN."""
    keys = {v.strip().casefold() for v in (value, parsed) if v and v.strip()}
    if not keys:
        return []
    primary = normalize_barcode(parsed or value).casefold()
    found = {}

    def add(row, kind):
        result = found.setdefault(row["barcode"], dict(barcode=row["barcode"], name=row["name"], fields=[]))
        if kind not in result["fields"]:
            result["fields"].append(kind)

    # Narrow down imported JSON and multi-line serials in SQL, then check whole
    # identifiers instead of accepting arbitrary substrings or SQL wildcards.
    for key in keys:
        params = dict(key=key, primary=primary, term="%"+key+"%", unicode=int(not key.isascii()))
        rows = fetchall("""SELECT barcode,name,item_barcode,pn_barcode,shared_data,inventree_data
            FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) articles WHERE lower(barcode)=:primary OR lower(barcode)=:key
            OR lower(item_barcode)=:key OR lower(pn_barcode)=:key
            OR lower(shared_data) LIKE :term OR lower(inventree_data) LIKE :term OR :unicode=1""", params)
        for row in rows:
            for field, code in _identifiers(row):
                if code and (str(code).strip().casefold() in keys or
                             (field == "Codice principale" and code.casefold() == primary)):
                    add(row, field)
        if lots:
            for row in fetchall("""SELECT a.barcode,a.name,b.batch_code,b.serial_numbers FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) b
                    JOIN (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) a ON a.barcode=b.article_barcode
                    WHERE lower(b.batch_code)=:key OR lower(b.serial_numbers) LIKE :term OR :unicode=1""", params):
                if (row["batch_code"] or "").strip().casefold() in keys:
                    add(row, "Lotto")
                if any(s.casefold() in keys for s in lines(row["serial_numbers"])):
                    add(row, "Seriale")
            for row in fetchall("""SELECT a.barcode,a.name,w.payload,w.kind FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) a
                    JOIN (SELECT * FROM work_records WHERE warehouse_id=:active_wh) w ON w.article=a.barcode WHERE w.kind IN ('use_active','loans_active')"""):
                if any(s.casefold() in keys for s in json.loads(row["payload"])["serials"]):
                    add(row, "In uso" if row["kind"] == "use_active" else "In prestito")
    return sorted(found.values(), key=lambda r: (r["name"].casefold(), r["barcode"]))


def lines(raw):
    if not isinstance(raw, (str, type(None))):
        raise Conflict(tr("Inserisci un seriale per riga."))
    return [s.strip() for s in (raw or "").splitlines() if s.strip()]


def validate(barcode, raw, quantity, batch_id=None):
    """Caller holds the article lock, including when adding a second lot."""
    numbers = lines(raw)
    if len(numbers) > quantity:
        raise Conflict(tr("Ci sono più seriali che unità. Seleziona i seriali in uscita o correggi la quantità."))
    if not numbers:
        return ""
    from .plugins.workshop.store import check_lent
    check_lent(barcode, numbers)
    folded = {s.casefold() for s in numbers}
    if len(folded) != len(numbers):
        raise Conflict(tr("Seriale ripetuto nel lotto. Inserisci un solo componente per riga."))
    for row in fetchall("SELECT id,serial_numbers FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches WHERE article_barcode=:key", {"key":barcode}):
        if row["id"] != batch_id and any(s.casefold() in folded for s in lines(row["serial_numbers"])):
            raise Conflict(tr("Seriale già presente in un altro lotto dell’articolo."))
    return "\n".join(numbers)


def remaining(batch, quantity, selected):
    numbers = lines(batch["serial_numbers"])
    if not isinstance(selected, list) or not all(isinstance(s, str) for s in selected):
        raise Conflict(tr("Selezione dei seriali non valida."))
    removed = set(selected)
    if (len(removed) != len(selected) or not removed.issubset(numbers)
            or len(numbers) != len(set(numbers))):
        raise Conflict(tr("Controlla i seriali del lotto. La selezione è cambiata o contiene duplicati."))
    if removed and len(removed) > batch["quantity"] - quantity:
        raise Conflict(tr("Hai selezionato più seriali delle unità in uscita."))
    kept = [s for s in numbers if s not in removed]
    if len(kept) > quantity:
        raise Conflict(tr("Seleziona i seriali delle unità in uscita prima di ridurre la giacenza."))
    return "\n".join(kept)
