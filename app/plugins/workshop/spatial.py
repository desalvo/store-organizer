"""Versioned read-only stock views and revisioned, metric warehouse plans."""

import base64
from datetime import datetime, timezone
import json
from uuid import uuid4
import math
from pathlib import Path
import re
import subprocess  # nosec B404
import sys

from flask import Blueprint, Response, abort, jsonify, request, url_for
from flask_login import current_user, login_required

from ... import db, locations, maintenance, stock_codes
from ...database import fetchall, maintenance_scope, transaction
from ...i18n import tr
from ...routes import _audit
from ...security import generate_csrf_token
from . import active, search
from .store import put, read, records, remove

spatial = Blueprint("spatial", __name__, url_prefix="/api/spatial/v1")
LIMIT = 512 * 1024


@spatial.before_request
@login_required
def access():
    if not {"ar", "mapper"}.intersection(active()):
        abort(403)
    if request.method in ("POST", "PUT") and (
        request.content_length is None or request.content_length > LIMIT
    ):
        abort(413)


@spatial.after_request
def private(response):
    response.headers["Cache-Control"] = "private, no-store"
    return response


@spatial.errorhandler(ValueError)
def invalid(exc):
    return jsonify(error=tr("Verifica i campi e la selezione.")), 400


def check(ok):
    if not ok:
        raise ValueError()


def body():
    try:
        # Bound actual bytes even if a proxy passes an inconsistent Content-Length.
        check(request.is_json)
        raw = request.stream.read(LIMIT + 1)
        check(len(raw) <= LIMIT)
        data = json.loads(raw)
    except RecursionError as exc:
        raise ValueError() from exc
    check(isinstance(data, dict))
    return data


def text(s, limit=80):
    check(isinstance(s, str) and 0 < len(s.strip()) <= limit and s.isprintable())
    return s.strip()


def mapper(admin=False):
    if "mapper" not in active() or (admin and not current_user.is_admin):
        abort(403)


@spatial.get("/capabilities")
def capabilities():
    enabled = active()
    return jsonify(
        version=1,
        csrf=generate_csrf_token(),
        ar="ar" in enabled,
        mapper="mapper" in enabled,
        edit="mapper" in enabled and current_user.is_admin,
        worker={"geometry": "geometry" in enabled and "mapper" in enabled},
        stereo="geometry" in enabled and "mapper" in enabled and current_user.is_admin,
        max_bytes=LIMIT,
        units="m",
        axes=["right", "up", "toward_viewer"],
    )


def lookup(uids):
    output = {}
    for p in locations.listing():
        uid = p["uid"]
        if uids is None or uid in uids:
            output[uid] = dict(
                uid=uid,
                label=p["label"],
                units=int(p["units"]),
                lots=int(p["lots"]),
                url=url_for("store_organizer.location_detail", uid=uid),
            )
    return output


@spatial.get("/locations")
def places():
    return jsonify(locations=list(lookup(None).values()))


@spatial.post("/resolve")
def resolve():
    codes = body().get("codes")
    check(isinstance(codes, list) and 1 <= len(codes) <= 12)
    ids = []
    for code in codes:
        code = text(code, 4096)
        try:
            ids.append(locations.destination(code, "")["uid"])
        except ValueError:
            ids.append(None)
    by_id = lookup(set(ids))
    for uid, place in by_id.items():
        rows = fetchall(
            """SELECT b.article_barcode AS barcode,a.name,a.image_url,b.batch_code,
                         b.id,b.quantity FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) b JOIN (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) a
                         ON a.barcode=b.article_barcode WHERE b.location_id=:uid AND b.quantity>0
                         ORDER BY lower(a.name),b.article_barcode,b.id""",
            {"uid": uid},
        )
        items = {}
        for row in rows:
            code = row["barcode"]
            entry = items.setdefault(
                code,
                dict(
                    code=code,
                    name=row["name"],
                    units=0,
                    batches=[],
                    url=url_for("store_organizer.article_detail", barcode=code),
                    image=row["image_url"] if re.match(r"^/[^/\\]", row["image_url"] or "") else "",
                ),
            )
            entry["batches"].append(dict(id=row["id"], code=row["batch_code"], units=row["quantity"]))
            entry["units"] += row["quantity"]
        place["items"] = list(items.values())
    return jsonify(results=[by_id.get(uid) for uid in ids])


@spatial.post("/find")
def find():
    query = text(body().get("q"), 320)
    exact = {o["barcode"] for o in stock_codes.matches(query)}
    if not exact:
        exact = {r["code"] for r in search.search({"q": query}, active())["results"]}
    matches = {}
    for row in fetchall(
        """SELECT DISTINCT location_id,article_barcode FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches
                              WHERE quantity>0 AND location_id<>'' ORDER BY location_id,article_barcode"""
    ):
        if row["article_barcode"] in exact:
            matches.setdefault(row["location_id"], []).append(row["article_barcode"])
    return jsonify(matches=matches)


def scalar(n, low, high):
    check(type(n) in (float, int) and low <= n <= high and math.isfinite(n))
    return n


def group(source, key, limit):
    rows = source.get(key)
    check(isinstance(rows, list) and len(rows) <= limit and all(isinstance(x, dict) for x in rows))
    return rows


def elements(source, w, d, h):
    """Metres, centre X/Z, base Y, positive yaw towards +Z. Never drop a detection."""
    seen, items = set(), []
    for o in group(source, "objects", 1600):
        ident = text(o.get("id"), 80)
        check(re.fullmatch(r"[a-zA-Z0-9_-]+", ident) and ident not in seen)
        seen.add(ident)
        kind = text(o.get("kind"), 40)
        check(re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", kind))
        obj = dict(id=ident, name=text(o.get("name")), kind=kind,
                   x=scalar(o.get("x"), 0, w), z=scalar(o.get("z"), 0, d),
                   y=scalar(o.get("y"), 0, h),
                   yaw=scalar(o.get("yaw", 0), -math.tau, math.tau),
                   width=scalar(o.get("width"), .001, 1500),
                   height=scalar(o.get("height"), .001, h + 1e-5),
                   depth=scalar(o.get("depth"), .001, 1500))
        check(obj["height"] + obj["y"] <= h + 1e-5)
        c, t = abs(math.cos(obj["yaw"])), abs(math.sin(obj["yaw"]))
        for key, extent, side in (("x", c * obj["width"] + t * obj["depth"], w),
                                  ("z", t * obj["width"] + c * obj["depth"], d)):
            # Allow thin wall sections centred on a boundary.
            check(extent / 2 <= min(obj[key], side - obj[key]) + .06)
        for key in ("source", "confidence", "category", "scan"):
            if key in o:
                obj[key] = text(o[key], 120)
        for key in ("manual", "renamed"):
            if key in o:
                check(type(o[key]) is bool)
                obj[key] = o[key]
        if "color" in o:
            color = text(o["color"], 7)
            check(re.fullmatch(r"#[a-fA-F0-9]{6}", color))
            obj["color"] = color
        if "texture" in o:
            # Fixed RGB raster. No metadata, URLs, markup or untrusted image decoder.
            raw = text(o["texture"], 25600)
            check(len(base64.b64decode(raw, validate=True)) in (32 * 32 * 3, 80 * 80 * 3))
            obj["texture"] = raw
        if "transform" in o:
            matrix = o["transform"]
            check(isinstance(matrix, list) and len(matrix) == 16)
            obj["transform"] = [scalar(n, -10000, 10000) for n in matrix]
        items.append(obj)
    return items


def capture(raw):
    check(isinstance(raw, dict))
    w, d, h = [scalar(raw.get(k), .1, 1000) for k in ("width", "depth", "height")]
    check(raw.get("source") in ("RoomPlan", "ARCore", "Stereo", "Mobile"))
    return dict(width=w, depth=d, height=h, source=raw["source"], objects=elements(raw, w, d, h))


@spatial.post("/scans")
def register_scan():
    mapper(True)
    data = body()
    check(data.get("confirm") is True)
    scan = capture(data.get("scan"))
    check(len(json.dumps(scan, ensure_ascii=False).encode()) < LIMIT - 1024)
    key = uuid4().hex
    meta = dict(id=key, time=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                count=len(scan["objects"]), source=scan["source"])
    with transaction():
        maintenance.lock()
        if read("module", "mapper") != "enabled":
            abort(403)
        if len(records("scan_index")) >= 100:
            return jsonify(error=tr("Archivio pieno. Elimina un rilievo e riprova.")), 409
        put("scan_index", key, meta)
        put("room_scan", key, scan)
        _audit("spatial_scan", key, str(meta["count"]))
    return jsonify(meta=meta, scan=scan), 201


@spatial.get("/scans")
def scans():
    mapper(True)
    return jsonify(scans=sorted(records("scan_index").values(), key=lambda o: o["time"], reverse=True))


@spatial.get("/scans/<key>")
def open_scan(key):
    mapper(True)
    scan = read("room_scan", key)
    if not scan:
        abort(404)
    return jsonify(scan=scan)


@spatial.post("/scans/<key>/remove")
def delete_scan(key):
    mapper(True)
    check(body().get("confirm") is True)
    with transaction():
        maintenance.lock()
        if read("module", "mapper") != "enabled":
            abort(403)
        if not read("scan_index", key):
            abort(404)
        remove("room_scan", key)
        remove("scan_index", key)
        _audit("spatial_remove_scan", key, "")
    return jsonify(ok=True)


def validate(plan):
    """Whitelist the wire format, checking bounds before any persistent write."""
    check(isinstance(plan, dict) and type(plan.get("version")) is int and plan["version"] == 1)
    check(plan.get("units") == "m")
    uids = {r["uid"] for r in locations.options()}
    rooms, ids, positions = [], set(), set()
    elevations, levels_by_height = {}, {}
    shelves = 0
    for r in group(plan, "rooms", 128):
        rid = text(r.get("id"), 64)
        check(re.fullmatch(r"[a-zA-Z0-9_-]+", rid) and rid not in ids)
        ids.add(rid)
        w, d, h = [scalar(r.get(k), 0.1, 1000) for k in ("width", "depth", "height")]
        room = dict(
            id=rid,
            building=text(r.get("building")),
            floor=text(r.get("floor")),
            elevation=scalar(r.get("elevation"), -1000, 10000),
            name=text(r.get("name")),
            x=scalar(r.get("x"), -10000, 10000),
            z=scalar(r.get("z"), -10000, 10000),
            width=w,
            depth=d,
            height=h,
            shelves=[],
            anchors=[],
        )
        key = room["building"], room["floor"]
        altitude = room["building"], room["elevation"]
        check(elevations.setdefault(key, room["elevation"]) == room["elevation"])
        check(levels_by_height.setdefault(altitude, room["floor"]) == room["floor"])
        for s in group(r, "shelves", 128):
            levels = s.get("levels")
            check(type(levels) is int and 1 <= levels <= 16)
            width = scalar(s.get("width"), .05, 1500)
            depth = scalar(s.get("depth"), .05, 1500)
            x, z = scalar(s.get("x"), -1000, w), scalar(s.get("z"), -1000, d)
            # Validate the actual oriented footprint. Older racks have no
            # identity, elevation or rotation and retain their original format.
            cx, cz = x + width / 2, z + depth / 2
            angle = scalar(s.get("yaw", 0), -math.tau, math.tau)
            co, si = abs(math.cos(angle)), abs(math.sin(angle))
            check(width * co + depth * si <= 2 * min(cx, w - cx) + 1e-7)
            check(width * si + depth * co <= 2 * min(cz, d - cz) + 1e-7)
            candidate = dict(s, id=s.get("id", "legacy"), x=cx, z=cz,
                             y=s.get("y", 0), kind="shelf", yaw=angle)
            item = elements({"objects": [candidate]}, w, d, h)[0]
            check(item["height"] >= .05)
            item.update(x=x, z=z, levels=levels)
            for key in ("id", "y", "yaw", "kind"):
                if key == "kind" or key not in s:
                    item.pop(key)
            room["shelves"].append(item)
            shelves += 1
        for a in group(r, "anchors", 1024):
            uid = text(a.get("uid"), 32)
            check(uid in uids and uid not in positions)
            positions.add(uid)
            room["anchors"].append(
                dict(
                    uid=uid,
                    x=scalar(a.get("x"), 0, w),
                    y=scalar(a.get("y"), 0, h),
                    z=scalar(a.get("z"), 0, d),
                )
            )
        if "objects" in r:
            room["objects"] = elements(r, w, d, h)
        identities = [o["id"] for o in room.get("objects", []) + room["shelves"] if "id" in o]
        check(len(identities) == len(set(identities)))
        rooms.append(room)
    check(shelves <= 512 and len(positions) <= 2048)
    clean = dict(version=1, units="m", rooms=rooms)
    check(len(json.dumps(clean, ensure_ascii=False).encode()) < LIMIT - 1024)
    return clean


def current():
    return available(read("spatial", "main", dict(revision=0, plan=dict(version=1, units="m", rooms=[]))))


def available(state):
    # A rollback never resurrects an inventory location that was deleted.
    valid = {p["uid"] for p in locations.options()}
    for r in state["plan"]["rooms"]:
        r["anchors"] = [a for a in r["anchors"] if a["uid"] in valid]
    return state


@spatial.get("/map")
def get_map():
    mapper()
    return jsonify(current())


@spatial.post("/preview")
def preview():
    mapper(True)
    return jsonify(plan=validate(body().get("plan")))


def history_limit():
    return int(db.get_config("mapper.history", "10"))


def prune(limit):
    for ref in sorted(records("map_index"), key=int, reverse=True)[limit:]:
        remove("map_version", ref)
        remove("map_index", ref)


def configure_history(limit, expected):
    check(0 <= limit <= 100)
    with transaction():
        maintenance.lock()
        check(history_limit() == expected)
        db.set_config("mapper.history", str(limit))
        for row in fetchall("SELECT id FROM warehouses ORDER BY id"):
            with maintenance_scope(row["id"]):
                prune(limit)
        _audit("config_update", "mapper.history", str(limit))


@spatial.get("/history")
def versions():
    mapper(True)
    return jsonify(limit=history_limit(),
                   versions=sorted(records("map_index").values(), key=lambda o: -o["revision"]))


@spatial.get("/history/<int:revision>")
def inspect_version(revision):
    mapper(True)
    old = read("map_version", revision)
    if not old:
        abort(404)
    return jsonify(available(old))


def store_version(previous, plan):
    limit = history_limit()
    last = previous["revision"]
    if last and limit:
        put("map_version", str(last), previous)
        put("map_index", str(last), dict(revision=last, rooms=len(previous["plan"]["rooms"]),
                                        time=datetime.now(timezone.utc).isoformat(timespec="seconds")))
        prune(limit)
    result = dict(revision=last + 1, plan=plan)
    put("spatial", "main", result)
    return result


@spatial.put("/map")
@spatial.post("/history/reset")
@spatial.post("/history/<int:rollback>/restore")
def save_map(rollback=None):
    mapper(True)
    data = body()
    check(data.get("confirm") is True and type(data.get("revision")) is int)
    with transaction():
        maintenance.lock()
        if read("module", "mapper") != "enabled":
            abort(403)
        previous = current()
        if previous["revision"] != data["revision"] or (
            request.method == "PUT" and data.get("supportsObjects") is not True
            and any(r.get("objects") for r in previous["plan"]["rooms"])
        ):
            return jsonify(error=tr("Mappa modificata. Ricarica prima di salvare.")), 409
        if request.method == "POST" and rollback is None:
            prune(0)
            _audit("spatial_history_reset", str(previous["revision"]))
            return jsonify(ok=True)
        if rollback is not None:
            old = read("map_version", rollback)
            if not old:
                abort(404)
            plan = validate(available(old)["plan"])
        else:
            plan = validate(data.get("plan"))
        result = store_version(previous, plan)
        _audit("spatial_rollback" if rollback is not None else "spatial_map",
               str(result["revision"]), str(rollback if rollback is not None else len(plan["rooms"])))
    return jsonify(result)


@spatial.post("/worker/<operation>")
def process(operation):
    mapper(True)
    if "geometry" not in active():
        abort(403)
    data = body()
    if operation == "stereo":
        check(data.get("confirm") is True)
        try:
            result = subprocess.run(  # nosec B603
                [sys.executable, "-IB", str(Path(__file__).with_name("survey.py"))],
                input=json.dumps(data, separators=(",", ":")).encode(),
                capture_output=True,
                timeout=9,
                env={"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"},
            )
            if result.returncode == 2:
                return (
                    jsonify(
                        error=tr("Foto non compatibili. Controlla allineamento e punti di riferimento.")
                    ),
                    422,
                )
            result.check_returncode()
            return jsonify(json.loads(result.stdout))
        except (OSError, subprocess.SubprocessError):
            return jsonify(error=tr("Worker occupato o non disponibile. Riprova.")), 503
    if operation == "glb":
        payload = validate(data.get("plan"))
        check(payload["rooms"])
    elif operation == "grid" and "map" in active():
        valid = {x["uid"] for x in locations.options()}
        payload = {k: v for k, v in records("grid").items() if k in valid}
        check(
            0 < len(payload) <= 2048 and len(json.dumps(payload, ensure_ascii=False).encode()) <= LIMIT
        )
    else:
        abort(404)
    script = Path(__file__).with_name("geometry.py")
    try:
        # Fixed path, isolated Python, no shell or user-supplied executable.
        result = subprocess.run(  # nosec B603
            [sys.executable, "-IBS", str(script), operation],
            input=json.dumps(payload, ensure_ascii=False).encode(),
            capture_output=True,
            env={},
            timeout=6,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return jsonify(error=tr("Worker occupato o non disponibile. Riprova.")), 503
    if operation == "glb":
        return Response(
            result.stdout,
            mimetype="model/gltf-binary",
            headers={"Content-Disposition": 'attachment; filename="store-organizer.glb"'},
        )
    return jsonify(plan=validate(json.loads(result.stdout)))
