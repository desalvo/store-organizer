"""Upgrade pre-directory PostgreSQL locations under the bootstrap transaction."""
from uuid import uuid4

from . import locations
from .database import execute, fetchall, fetchone


def preserve_directory():
    """Keep the original table, including unknown columns, constraints and incoming FKs."""
    columns = {r["name"] for r in fetchall("""
        SELECT attname AS name FROM pg_catalog.pg_attribute
        WHERE attrelid=to_regclass('locations') AND attnum>0 AND NOT attisdropped""")}
    if not columns:
        return False
    required = {"uid", "name", "position", "notes", "label", "norm", "external_id"}
    if required <= columns and "warehouse_id" in columns:
        return False
    if required <= columns:
        unique = {r["name"] for r in fetchall("""
            SELECT a.attname AS name FROM pg_catalog.pg_index i
            JOIN pg_catalog.pg_attribute a ON a.attrelid=i.indrelid AND a.attnum=i.indkey[0]
            WHERE i.indrelid='locations'::regclass AND i.indisunique AND i.indisvalid
              AND i.indimmediate AND i.indnkeyatts=1 AND i.indpred IS NULL""")}
        if {"uid", "norm", "external_id"} <= unique:
            return False
    # A name collision is a reason to roll back, never to replace an older copy.
    execute("ALTER TABLE locations RENAME TO legacy_locations")
    for idx in ("place_path","place_external"):
        if fetchone("""SELECT 1 FROM pg_index WHERE indrelid='legacy_locations'::regclass
                    AND indexrelid=to_regclass(:name)""", dict(name=idx)):
            execute(f"ALTER INDEX {idx} RENAME TO legacy_{idx}")
    return True


def _text(row, *names):
    for name in names:
        if row.get(name) is not None:
            value = str(row[name]).strip()
            if value:
                return value
    return ""


def _path(row, by_id):
    parts = []
    seen = set()
    while row and id(row) not in seen:
        seen.add(id(row))
        path = _text(row, "full_path", "path", "label", "location")
        name = _text(row, "place", "name", "title", "code")
        position = _text(row, "position")
        if path and path != name:
            parts.append(path)
            break
        if not (name or path):
            break
        parts.append(name or path)
        if position:
            parts.append(position)
            break
        row = by_id.get(_text(row, "parent_id"))
    return " / ".join(reversed(parts))


def _reference_column():
    # A foreign key to a different catalogue must not be matched by coincidence.
    key = fetchone("""
        SELECT target.attname AS name, fk.confrelid='legacy_locations'::regclass AS local
        FROM pg_catalog.pg_constraint fk
        JOIN pg_catalog.pg_attribute src ON src.attrelid=fk.conrelid AND src.attnum=fk.conkey[1]
        JOIN pg_catalog.pg_attribute target ON target.attrelid=fk.confrelid AND target.attnum=fk.confkey[1]
        WHERE fk.conrelid='article_batches'::regclass AND fk.contype='f'
          AND src.attname='legacy_location_id' AND cardinality(fk.conkey)=1""")
    if key:
        return key["name"] if key["local"] else None
    return "id"


def import_directory():
    """Copy known fields and link lots before the ordinary path-only backfill."""
    rows = fetchall("SELECT * FROM legacy_locations")
    by_id = {_text(r, "id"): r for r in rows if _text(r, "id")}
    numeric = fetchone("""SELECT 1 FROM pg_catalog.pg_attribute
        WHERE attrelid='article_batches'::regclass AND attname='legacy_location_id'
        AND atttypid IN ('smallint'::regtype, 'integer'::regtype, 'bigint'::regtype) AND NOT attisdropped""")
    reference = _reference_column() if numeric else None
    # Only match IDs actually present in the stock table. Some older catalogues
    # had non-numeric IDs, or stored the full hierarchy only on the batch.
    paths = {}
    if reference:
        for batch in fetchall("""SELECT DISTINCT legacy_location_id, location FROM article_batches
                WHERE legacy_location_id IS NOT NULL ORDER BY location"""):
            recorded = paths.setdefault(str(batch["legacy_location_id"]), {})
            label = batch["location"]
            if label and label.strip():
                recorded.setdefault(locations.normalize(label), []).append(label)

    used, uids, external_ids = set(), set(), set()
    for row in sorted(rows, key=lambda r: (_text(r, "uid"), _text(r, "id"))):
        key = _text(row, reference) if reference else ""
        label = _path(row, by_id)
        recorded = paths.get(key, {})
        if len(recorded) == 1 and (not label or "/" not in label):
            candidate = next(iter(recorded.values()))[0].strip()
            if not label or locations.normalize(candidate.split("/")[-1]) == locations.normalize(label):
                label = candidate
        legacy_id = _text(row, "legacy_id", "id")
        legacy_qr = _text(row, "legacy_qr", "qr_code")
        if not label and "place" in row and legacy_id:
            label = f"Ubicazione #{legacy_id}"
        if not label:
            continue
        uid = _text(row, "uid")
        if not uid or uid in uids:
            uid = uuid4().hex
        external = _text(row, "external_id")
        notes = _text(row, "notes", "description", "comment")
        values = locations.from_label(label, notes)
        # "place" is a name in its own right, even when it contains a slash.
        # Old lots can store just the name, or name and position in either order.
        place, position = _text(row, "place"), _text(row, "position")
        if place and (position or label == place):
            values = locations.fields(place, position, notes)
        aliases = {values["norm"]}
        if place:
            aliases.add(locations.normalize(place))
            if position:
                for separator in (" / ", " - ", " · "):
                    aliases.add(locations.normalize(place + separator + position))
                    aliases.add(locations.normalize(position + separator + place))
        matches = [path for alias in aliases for path in recorded.get(alias, [])]
        # Homonymous shelves with distinct identities must retain separate balances.
        if values["norm"] in used:
            suffix = _text(row, "id") or uid
            values = locations.fields(f"{values['name']} [{suffix}]", values["position"], notes)
            while values["norm"] in used:
                values = locations.from_label(f"{values['label']} [{uid}]", notes)
        execute("""INSERT INTO locations(uid, name, position, notes, label, norm, external_id, legacy_id, legacy_qr)
                   VALUES(:uid, :name, :position, :notes, :label, :norm, :external_id, :legacy_id, :legacy_qr)""",
                dict(values, uid=uid, legacy_id=legacy_id, legacy_qr=legacy_qr,
                     external_id=external if external and external not in external_ids else None))
        used.add(values["norm"])
        uids.add(uid)
        external_ids.add(external)
        if key in paths:
            # Leave conflicting paths for the path-only migration. A reused
            # number must never silently move a batch to a different shelf.
            execute("""UPDATE article_batches SET location_id=:uid, location=:label
                       WHERE legacy_location_id=:key AND coalesce(location_id,'')=''
                         AND (coalesce(btrim(location),'')='' OR location=ANY(:matches))""",
                    dict(uid=uid, label=values["label"], key=int(key), matches=matches))
        if not numeric:
            execute("""UPDATE article_batches SET location_id=:uid, location=:label
                       WHERE location_id=:old""",
                    dict(uid=uid, label=values["label"], old=_text(row, "uid", "id") or None))
