"""Versioned read-only stock views and revisioned, metric warehouse plans."""

import json
import math
from pathlib import Path
import re
import subprocess  # nosec B404
import sys

from flask import Blueprint, Response, abort, jsonify, request, url_for
from flask_login import current_user, login_required

from ... import locations, maintenance, stock_codes
from ...database import fetchall, transaction
from ...i18n import tr
from ...routes import _audit
from ...security import generate_csrf_token
from . import active, search
from .store import put, read, records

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
            x, z = scalar(s.get("x"), 0, w), scalar(s.get("z"), 0, d)
            levels = s.get("levels")
            check(type(levels) is int and 1 <= levels <= 16)
            room["shelves"].append(
                dict(
                    name=text(s.get("name")),
                    x=x,
                    z=z,
                    levels=levels,
                    width=scalar(s.get("width"), 0.05, w - x + 1e-8),
                    depth=scalar(s.get("depth"), 0.05, d - z + 1e-8),
                    height=scalar(s.get("height"), 0.05, h),
                )
            )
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
        rooms.append(room)
    check(shelves <= 512 and len(positions) <= 2048)
    clean = dict(version=1, units="m", rooms=rooms)
    check(len(json.dumps(clean, ensure_ascii=False).encode()) < LIMIT - 1024)
    return clean


def current():
    state = read("spatial", "main", dict(revision=0, plan=dict(version=1, units="m", rooms=[])))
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


@spatial.put("/map")
def save_map():
    mapper(True)
    data = body()
    check(data.get("confirm") is True and type(data.get("revision")) is int)
    with transaction():
        maintenance.lock()
        if read("module", "mapper") != "enabled":
            abort(403)
        if current()["revision"] != data["revision"]:
            return jsonify(error=tr("Mappa modificata. Ricarica prima di salvare.")), 409
        plan = validate(data.get("plan"))
        revision = data["revision"] + 1
        put("spatial", "main", dict(revision=revision, plan=plan))
        _audit("spatial_map", str(revision), str(len(plan["rooms"])))
    return jsonify(plan=plan, revision=revision)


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
