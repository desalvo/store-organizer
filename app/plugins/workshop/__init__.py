"""UI and permission boundaries for optional inventory workflows."""

from collections import Counter
import csv
import os
import re

from flask import Blueprint, abort, flash, g, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ... import db, labels, locations, maintenance, stock_codes
from ...database import transaction
from ...i18n import tr
from ...inventree_inventory import fingerprint
from ...routes import _audit
from ..languages import current
from . import kits, movement, search, services, supply, voice
from .store import (
    MODULES,
    SEARCH,
    WRITERS,
    clean,
    fail,
    number,
    put,
    read,
    records,
    remove,
    stale,
)

work = Blueprint("work", __name__)


def active():
    if "work_enabled" not in g:
        states = records("module")
        g.work_enabled = {
            k: v
            for k, v in MODULES.items()
            if states.get(k) == "enabled" and (current_user.can_write or k not in WRITERS)
        }
    return g.work_enabled


def allocations(kind):
    return records(kind + "_active") if kind in active() else {}


@work.app_context_processor
def plugin_context():
    if not current_user.is_authenticated:
        return {}
    enabled = active()
    used = Counter()
    for entry in allocations("use").values():
        used[entry["code"]] += entry["qty"]
    code = (request.view_args or {}).get("barcode", "")
    assigned = records("use_active", code) if code else {}
    loans = records("loans_active", code) if code else {}
    return dict(
        voice_models=voice.MODELS,
        local_voices=voice.installed() if "voice" in enabled else [],
        voice_model=read("settings", "model", "base") if "voice" in enabled else "",
        loaned=sum(v["qty"] for v in loans.values()),
        lamps=records("lamp") if "lights" in enabled else {},
        assignments=assigned.values(),
        held=sum(records("hold", code).values()) if code else 0,
        modules=enabled,
        module_names=MODULES,
        work_states=records("module") if current_user.is_admin else {},
        advanced=next((k for k in enabled if k in SEARCH), None),
        in_service=used,
        workshop_alerts=supply.alerts(enabled) if request.endpoint == "store_organizer.overview" else [],
        services_ready={
            k: bool(os.getenv("SO_" + k + "_URL")) for k in ("VOICE", "EMBED", "PRICE", "HA", "ALERT")
        },
    )


@work.after_request
def no_cache(response):
    response.headers["Cache-Control"] = "private, no-store"
    if request.endpoint == "work.page" and request.view_args["name"] in SEARCH and "voice" in active():
        response.headers["Permissions-Policy"] = "camera=(), microphone=(self), geolocation=()"
    if request.endpoint == "work.page" and request.view_args["name"] == "ar" and response.status_code == 200:
        mic = "(self)" if "voice" in active() else "()"
        response.headers["Permissions-Policy"] = f"camera=(self), microphone={mic}, geolocation=()"
    if request.endpoint == "work.page" and request.view_args["name"] == "mapper" and response.status_code == 200:
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), xr-spatial-tracking=(self)"
    return response


# The sprite position belongs to the tool, independently of display order.
ICONS = {key: i for i, key in enumerate((
    "voice", "speech", "count", "spec", "semantic", "kits", "use", "orders",
    "loans", "invoice", "warranty", "prices", "lights", "map", "ar", "mapper",
))}


def tool_order():
    saved = read("tool_order", current_user.get_id(), [])
    return list(dict.fromkeys([k for k in saved if k in ICONS] + list(ICONS)))


@work.get("/work")
@login_required
def home():
    enabled = active()
    return render_template("workshop/home.html", icons=ICONS, tools=[k for k in tool_order() if k in enabled])


@work.post("/api/work/order")
@login_required
def arrange_tools():
    """Only update this user's layout in the active warehouse, including for readers."""
    data = request.get_json()
    if not isinstance(data, dict):
        abort(400)
    order = data.get("order")
    if not isinstance(order, list) or not all(isinstance(k, str) for k in order):
        abort(400)
    with transaction():
        maintenance.lock()
        enabled = active()
        saved = tool_order()
        visible = [key for key in saved if key in enabled]
        if data.get("previous") != visible:
            abort(409)
        if sorted(order) != sorted(visible):
            abort(400)
        replacement = iter(order)
        put("tool_order", current_user.get_id(), [next(replacement) if k in enabled else k for k in saved])
    return jsonify(order=order)


@work.post("/api/work/transcribe")
@login_required
def transcribe():
    if "voice" not in active():
        abort(403)
    try:
        return jsonify(text=services.transcribe(request.files.get("file"), current()))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400


@work.post("/api/work/scan")
@login_required
def scan():
    if not {"count", "use", "loans"}.intersection(active()):
        abort(403)
    try:
        codes = (
            labels.reader_codes(request.files["file"])
            if "file" in request.files
            else [request.form.get("code", "")]
        )
        if len(codes) != 1:
            raise ValueError(tr("Scansiona un solo codice."))
        code = clean(codes[0], 4096)
        if request.form.get("place"):
            return jsonify(value=locations.destination(code, "")["uid"])
        owners = stock_codes.matches(code)
        specific = any(
            field in {"Seriale", "Lotto", "In uso", "In prestito"}
            for o in owners
            for field in o["fields"]
        )
        return jsonify(value=code, owners=[o["barcode"] for o in owners], specific=specific)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400


def get_context(name):
    key = request.args.get("code", "")
    ctx = dict(
        key=key,
        ref=request.args.get("ref", ""),
        today=movement.today(),
        revision=movement.revision,
        fp=fingerprint,
        serials=stock_codes.lines,
        places=locations.options(),
        categories=db.list_categories(),
        product=db.get_article(key) if key else None,
    )
    if name in SEARCH:
        ctx.update(
            aliases=read("settings", "aliases", ""),
            schemas=records("fields"),
            attributes=read("spec", key, {}),
            suggestions=search.hints(db.get_article(key) or {"categories": []})
            if name == "spec" and key
            else {},
            lamps=records("lamp"),
        )
    elif name in ("use", "loans", "warranty"):
        ctx["lots"] = db.list_article_batches(key) if key else []
        if name == "warranty":
            ctx["warranties"] = records("warranty")
        else:
            ctx.update(
                assigned=allocations(name),
                history=sorted(
                    records(name + "_log").values(),
                    key=lambda r: r["returned"] or r["start"],
                    reverse=True,
                ),
            )
    elif name == "count":
        ctx["sessions"] = {
            k: v for k, v in records("count").items() if v["actor"] == current_user.get_id()
        }
        ctx["session_data"] = ctx["sessions"].get(ctx["ref"])
    elif name == "kits":
        project = read("project", ctx["ref"])
        ctx.update(
            projects=records("project"),
            project=project,
            plan=kits.calculate(ctx["ref"], project)
            if project and project["status"] != "done"
            else None,
        )
    elif name == "orders":
        ctx.update(rules=list(supply.orders()), rule=read("rule", key, {}))
    elif name == "prices":
        offers, history = supply.compare(key)
        ctx.update(offers=offers, history=history)
    elif name == "invoice":
        ctx.update(receipts=records("receipt"))
    elif name in {"map", "lights"}:
        grid = records("grid")
        shelves = locations.listing()
        if key:
            ids = {b["location_id"] for b in db.list_article_batches(key) if b["quantity"] > 0}
            shelves = [s for s in shelves if s["uid"] in ids]
        for s in shelves:
            s.update(grid.get(s["uid"], dict(room="", x=0, y=0)))
        ctx.update(
            shelves=shelves,
            rooms=sorted({s["room"] for s in shelves if s["room"]}),
            lamps=records("lamp"),
        )
    return ctx


def write(name, op, f):
    if op in ("lamp", "aliases", "fields", "grid", "clear_grid", "unlink") and not current_user.is_admin:
        abort(403)
    actor = current_user.get_id()
    if name == "voice" and op == "aliases":
        put("settings", "aliases", clean(f.get("aliases"), 2000, True))
    elif name == "spec" and op == "fields":
        category = number(f.get("category"), 1)
        if not db.get_category(category):
            fail()
        put("fields", str(category), search.fields(f.get("fields", "")))
    elif name == "spec" and op == "attributes":
        search.attributes(f.get("code"), f.get("fields", ""))
    elif name in {"use", "loans"} and op in {"assign", "return"}:
        return (movement.assign if op == "assign" else movement.receive)(name, f, actor)
    elif name == "count":
        return movement.start(f, actor) if op == "start" else movement.count_op(f, actor)
    elif name == "kits":
        if op == "create":
            upload = request.files.get("file")
            body = upload.read(128001).decode("utf-8-sig") if upload else f.get("lines", "")
            return kits.create(f, body, actor)
        return kits.change(f, actor)
    elif name == "invoice" and op == "receive":
        supply.receive(f)
    elif name == "orders" and op == "rule":
        supply.save_rule(f)
    elif name == "orders" and op == "remove":
        remove("rule", f.get("code"))
    elif name == "prices" and op == "offer":
        supply.offer(f)
    elif name == "warranty" and op == "warranty":
        supply.warranty(f)
    elif name == "warranty" and op == "close":
        remove("warranty", f.get("ref"))
    elif name in {"lights", "map"}:
        uid = f.get("location")
        if not locations.get(uid):
            fail()
        if name == "lights" and op == "lamp":
            value = clean(f.get("target"), 170)
            if not re.fullmatch(r"light\.[a-z0-9_]+|mqtt:[a-zA-Z0-9_./-]{1,160}", value):
                fail()
            put("lamp", uid, value)
        elif name == "map" and op == "grid":
            tile = dict(
                room=clean(f.get("room")), x=number(f.get("x"), 1, 12), y=number(f.get("y"), 1, 12)
            )
            if any(k != uid and tile == v and locations.get(k) for k, v in records("grid").items()):
                raise ValueError(tr("Posizione già occupata."))
            put("grid", uid, tile)
        elif (name, op) in {("map", "clear_grid"), ("lights", "unlink")}:
            remove("grid" if name == "map" else "lamp", uid)
        else:
            fail()
    else:
        fail()
    return ""


@work.route("/work/<name>", methods=["GET", "POST"])
@login_required
def page(name):
    if name not in active():
        abort(403)
    form = request.form
    op = form.get("action", "")
    extra = {}
    try:
        if request.method == "POST":
            if name == "voice" and op in {"install_model", "delete_model", "choose_model"}:
                if not current_user.is_admin:
                    abort(403)
                key = form.get("model")
                target = voice.path(key)
                if op == "delete_model":
                    if form.get("confirm") != "1":
                        fail()
                    target.unlink(missing_ok=True)
                else:
                    if op == "install_model":
                        voice.install(key)
                    if key not in voice.installed():
                        fail()
                    put("settings", "model", key)
                    from ...model_recovery import selected
                    selected("voice")
                _audit("work_" + op, key)
                flash(tr("Salvato."), "ok")
                return redirect(url_for("work.page", name=name), 303)
            if op == "search" and name in SEARCH:
                extra["answer"] = search.search(form, active())
            elif name == "invoice" and op == "read":
                text = supply.extract(request.files["file"])
                extra.update(raw=text, proposal=supply.suggest(text))
            elif name == "lights" and op == "identify":
                services.illuminate(form.get("location"))
                _audit("work_identify", form.get("location"))
                flash(tr("Indicatore acceso."), "ok")
                return redirect(
                    url_for("store_organizer.location_detail", uid=form.get("location")), 303
                )
            else:
                if not current_user.can_write:
                    abort(403)
                if (
                    op
                    in {
                        "finish",
                        "consume",
                        "assign",
                        "return",
                        "reserve",
                        "receive",
                        "delete",
                        "release",
                        "cancel",
                        "remove",
                        "close",
                        "clear_grid",
                        "unlink",
                    }
                    and form.get("confirm") != "1"
                ):
                    fail()
                if name == "prices" and op == "refresh":
                    supply.refresh()
                    ref = ""
                else:
                    with transaction():
                        maintenance.lock()
                        if read("module", name) != "enabled":
                            stale()
                        ref = write(name, op, form)
                        _audit("work_" + name + "_" + op, ref or form.get("code", "")[:128])
                flash(tr("Salvato."), "ok")
                return redirect(
                    url_for(
                        "work.page",
                        name=name,
                        ref=ref if name in {"count", "kits"} else "",
                        code=form.get("code", "") if name not in {"kits", "count"} else "",
                    ),
                    303,
                )
        view = "search" if name in SEARCH else "assign" if name in {"use", "loans"} else name
        return render_template("workshop/" + view + ".html", name=name, **get_context(name), **extra)
    except stock_codes.Conflict as exc:
        abort(409, description=str(exc))
    except (ValueError, csv.Error, UnicodeError, TypeError, KeyError, AttributeError) as exc:
        abort(
            400,
            description=str(exc) if type(exc) is ValueError else tr("Verifica i campi e la selezione."),
        )


from . import contacts  # noqa: E402,F401  Register routes after the blueprint is defined.
