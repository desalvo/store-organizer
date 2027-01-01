"""Stable identities for shelf labels, independent of their displayed names."""
import re
from uuid import uuid4

from .database import database_backend, execute, fetchall, fetchone, transaction
from .i18n import tr


def normalize(value):
    return " / ".join(" ".join(part.split()).casefold() for part in value.split("/"))


def fields(name, position="", notes="", building="", floor_name="", room=""):
    name, position, notes = (str(value or "").strip() for value in (name, position, notes))
    if not name:
        raise ValueError(tr("Il nome dell’ubicazione è obbligatorio."))
    building, floor_name, room = (str(v or "").strip() for v in (building, floor_name, room))
    label = " / ".join(filter(None, (building, floor_name, room, position, name)))
    return dict(name=name, position=position, notes=notes, label=label, norm=normalize(label),
                building=building, floor_name=floor_name, room=room)


def from_label(label, notes=""):
    position, _, name = label.strip().rpartition("/")
    if not name.strip():
        return fields(label, notes=notes)
    return fields(name, position, notes)


def destination(code, origin):
    """Resolve a printed shelf identity locally. Never visit the scanned address."""
    if not code or len(code) > 4096 or "\0" in code:
        raise ValueError(tr("Identificativo ubicazione non valido."))
    tagged = re.fullmatch(r"STORE-ORGANIZER-LOCATION:([a-f0-9]{32})", code, re.I)
    address = re.fullmatch(r"(?:https?://[^/?#]+)?(?:/[^/?#]+)*/locations/([a-f0-9]{32}|[0-9]{1,10})/?", code, re.I)
    compact = re.fullmatch(r"SOL:([0-9]{1,39})", code, re.I)
    uid = number = ""
    if compact and int(compact[1]) < 2**128:
        uid = f"{int(compact[1]):032x}"
    elif tagged or (address and len(address[1]) == 32):
        uid = (tagged or address)[1].lower()
    elif address:
        number = address[1]
    elif re.fullmatch(r"[a-f0-9]{32}", code, re.I):
        uid = code.lower()
    elif re.fullmatch(r"[0-9]{1,10}", code):
        number = code
    elif re.match(r"(?:SO[ALB]|STORE-ORGANIZER-(?:BATCH|LOCATION)):", code, re.I):
        raise ValueError(tr("Identificativo ubicazione non valido."))
    rows = fetchall("""SELECT uid,label FROM (SELECT * FROM locations WHERE warehouse_id=:active_wh) locations WHERE uid=:uid OR legacy_qr=:code
                     OR (legacy_id<>'' AND legacy_id=:number) LIMIT 2""",
                    dict(uid=uid, code=code, number=number))
    if len(rows) != 1 or (uid and rows[0]["uid"] != uid):
        raise ValueError(tr("Codice ubicazione assente o ambiguo. Scansiona l’etichetta della destinazione."))
    if rows[0]["uid"] == origin:
        raise ValueError(tr("La destinazione coincide con l’origine."))
    return rows[0]


def options():
    return fetchall("SELECT uid,label FROM (SELECT * FROM locations WHERE warehouse_id=:active_wh) locations ORDER BY lower(label),uid")


def listing():
    return fetchall("""SELECT l.*, coalesce(b.lots,0) AS lots, coalesce(b.units,0) AS units
        FROM (SELECT * FROM locations WHERE warehouse_id=:active_wh) l LEFT JOIN (SELECT location_id,count(*) AS lots,sum(quantity) AS units
        FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches GROUP BY location_id) b ON b.location_id=l.uid ORDER BY lower(l.label),l.uid""")


def get(uid, lock=False):
    if lock and database_backend() == "postgresql":
        return fetchone("SELECT * FROM (SELECT * FROM locations WHERE warehouse_id=:active_wh) locations WHERE uid=:uid FOR UPDATE", {"uid":uid})
    return fetchone("SELECT * FROM (SELECT * FROM locations WHERE warehouse_id=:active_wh) locations WHERE uid=:uid", {"uid":uid})


@transaction()
def save(values, uid=None):
    if uid:
        if not get(uid, lock=True):
            raise ValueError(tr("Ubicazione non trovata."))
        if fetchone("SELECT uid FROM (SELECT * FROM locations WHERE warehouse_id=:active_wh) locations WHERE norm=:norm AND uid<>:uid", dict(values, uid=uid)):
            raise ValueError(tr("Esiste già un’ubicazione con lo stesso nome e posizione."))
        params = dict(values, uid=uid)
        execute("""UPDATE locations SET name=:name, position=:position, notes=:notes, label=:label,
                   building=:building, floor_name=:floor_name, room=:room,
                   norm=:norm WHERE warehouse_id=:active_wh AND uid=:uid""", params)
        execute("UPDATE article_batches SET location=:label WHERE warehouse_id=:active_wh AND location_id=:uid", params)
    else:
        uid = uuid4().hex
        inserted = fetchone("""INSERT INTO locations(warehouse_id, uid,name,position,notes,label,norm,building,floor_name,room)
            VALUES(:active_wh, :uid,:name,:position,:notes,:label,:norm,:building,:floor_name,:room) ON CONFLICT(warehouse_id,norm) DO NOTHING RETURNING uid""",
            dict(values, uid=uid))
        if not inserted:
            raise ValueError(tr("Esiste già un’ubicazione con lo stesso nome e posizione."))
    return get(uid)


@transaction()
def remove(uid):
    if not get(uid, lock=True):
        raise ValueError(tr("Ubicazione non trovata."))
    if fetchone("SELECT id FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches WHERE location_id=:uid LIMIT 1", {"uid":uid}):
        raise ValueError(tr("Sposta prima i lotti collegati a questa ubicazione."))
    execute("DELETE FROM locations WHERE warehouse_id=:active_wh AND uid=:uid", {"uid":uid})


def ensure(values, external_id=None, enrich=True):
    """Match the original InvenTree identity even after a local rename."""
    found = None
    if external_id:
        found = fetchone("SELECT * FROM (SELECT * FROM locations WHERE warehouse_id=:active_wh) locations WHERE external_id=:key", {"key":external_id})
    if not found:
        found = fetchone("SELECT * FROM (SELECT * FROM locations WHERE warehouse_id=:active_wh) locations WHERE norm=:norm", values)
        if found and external_id and found["external_id"] and found["external_id"] != external_id:
            raise ValueError(tr("Due ubicazioni InvenTree hanno lo stesso percorso. Distinguile prima dell’importazione."))
    if not found:
        found = save(values)
    if external_id and not found["external_id"]:
        execute("UPDATE locations SET external_id=:key WHERE warehouse_id=:active_wh AND uid=:uid", dict(key=external_id, uid=found["uid"]))
    if enrich and values["notes"] and not found["notes"]:
        execute("UPDATE locations SET notes=:notes WHERE warehouse_id=:active_wh AND uid=:uid", dict(notes=values["notes"], uid=found["uid"]))
    return found


def assignment(uid, legacy=""):
    if uid:
        place = get(uid, lock=True)
        if not place:
            raise ValueError(tr("Ubicazione inesistente. Aggiorna l’elenco."))
    elif legacy and legacy.strip():
        place = ensure(from_label(legacy))
    else:
        return "", ""
    return place["uid"], place["label"]


def preserve_numeric_key():
    """Keep legacy shelf numbers and any foreign key on the original column.

    Called under the PostgreSQL bootstrap lock, before adding the text UID.
    The directory upgrade resolves known historical keys first. Remaining
    batches can be linked by recorded path.
    """
    if not fetchone("""SELECT 1 FROM pg_catalog.pg_attribute
            WHERE attrelid='article_batches'::regclass
              AND attname='location_id' AND NOT attisdropped
              AND atttypid IN ('smallint'::regtype, 'integer'::regtype, 'bigint'::regtype)"""):
        return False

    # PostgreSQL keeps the old constraints and indexes on the renamed column.
    # A name collision must abort the transaction, never overwrite a prior copy.
    execute("ALTER TABLE article_batches RENAME COLUMN location_id TO legacy_location_id")
    execute("""ALTER TABLE article_batches
               ALTER COLUMN legacy_location_id DROP NOT NULL,
               ALTER COLUMN legacy_location_id DROP DEFAULT""")
    if fetchone("""SELECT 1 FROM pg_catalog.pg_index
                   WHERE indrelid='article_batches'::regclass
                     AND indexrelid=to_regclass('stock_location')"""):
        execute("ALTER INDEX stock_location RENAME TO stock_legacy_location")
    return True



def migrate():
    for row in fetchall("""SELECT DISTINCT location FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches
                           WHERE location<>'' AND coalesce(location_id,'')='' ORDER BY location"""):
        uid, label = assignment("", row["location"])
        execute("""UPDATE article_batches SET location_id=:uid, location=:label
                   WHERE warehouse_id=:active_wh AND location=:old AND coalesce(location_id,'')=''""",
                dict(uid=uid, label=label, old=row["location"]))
