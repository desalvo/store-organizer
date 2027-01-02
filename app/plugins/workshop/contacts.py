"""Warehouse-scoped assignment destinations. No contact data in URLs or audit details."""
import base64
import io
import re
from uuid import uuid4

from flask import abort, flash, jsonify, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from ... import maintenance, stock_codes
from ...database import fetchall, transaction
from ...i18n import tr
from ...inventree_inventory import fingerprint
from ...routes import _audit
from . import active, work
from .store import clean, fail, put, read, records, remove, stale

FIELDS = ("first", "surname", "project", "reference", "phone", "email", "address", "place", "notes")
KINDS = ("person", "project", "equipment", "other")
TYPES = {".pdf": (b"%PDF-", "application/pdf"), ".jpg": (b"\xff\xd8\xff", "image/jpeg"),
         ".jpeg": (b"\xff\xd8\xff", "image/jpeg"), ".png": (b"\x89PNG\r\n\x1a\n", "image/png")}


def access():
    if not current_user.can_write or not set(active()).intersection({"loans", "use", "kits"}):
        abort(403)


def entries():
    for kind in ("use_active", "loans_active", "use_log", "loans_log", "project"):
        for ref, item in records(kind).items():
            yield kind, ref, item


def sync(ref, label, old=None):
    # Rename cached labels in active assignments AND return history. A
    # forgotten identity must never be recoverable from a subsequent return.
    for kind, key, item in entries():
        field = "name" if kind == "project" else "owner"
        if item.get("contact") == ref or (old and "contact" not in item and item.get(field) == old):
            item[field] = label
            item["contact"] = ref if label else ""
            put(kind, key, item, item.get("code", ""))


def upload(person):
    files = person["files"]
    for file in request.files.getlist("attachment"):
        if not file or not file.filename:
            continue
        label = secure_filename(file.filename)
        ext = "." + label.rsplit(".", 1)[-1].lower()
        if len(files) >= 20 or ext not in TYPES or len(label) > 160:
            fail()
        head, mime = TYPES[ext]
        data = file.stream.read(5 * 1024 * 1024 + 1)
        if len(data) > 5 * 1024 * 1024 or not data.startswith(head):
            fail()
        key = uuid4().hex
        put("contact_file", key, base64.b64encode(data).decode("ascii"))
        files[key] = dict(name=label, mime=mime, size=len(data))


def details(form, name, default, files):
    kind = form.get("contact_type", default)
    if kind not in KINDS:
        fail()
    row = {k: clean(form.get("contact_" + k), 4000 if k == "notes" else 240, True) for k in FIELDS}
    if row["email"] and not re.fullmatch(r"[^\s@]+@[^\s@]+", row["email"]):
        fail()
    row.update(label=name, kind=kind, files=files)
    upload(row)
    return row


def resolve(form, field="owner"):
    """Inline creation runs in the same transaction as the stock movement."""
    label = clean(form.get(field))
    key = form.get("contact", "")
    if key:
        person = read("contact", key)
        if not person or person["label"] != label:
            stale()
        if request.files.getlist("attachment") and any(request.files.getlist("attachment")):
            fail()
        return key, label
    force = form.get("new_contact") == "1"
    matches = [(k, p["label"]) for k, p in records("contact").items()
               if p["label"].casefold() == label.casefold()]
    if matches and not force:
        if len(matches) != 1 or any(form.get("contact_" + k) for k in FIELDS) or any(request.files.getlist("attachment")):
            fail()
        return matches[0]
    key = uuid4().hex
    person = details(form, label, "project" if field == "name" else "person", {})
    put("contact", key, person)
    if not matches:
        sync(key, label, label)
    _audit("contact_create", key)
    return key, label


@work.post("/api/work/pick")
@login_required
def pick():
    kind = request.form.get("kind")
    if kind == "article":
        if not set(active()).intersection({"spec", "use", "loans", "warranty", "orders", "prices", "map", "invoice", "kits"}):
            abort(403)
    else:
        access()
    q = request.form.get("q", "").strip()
    if not q or len(q) > 160 or "\x00" in q:
        return jsonify(items=[])
    if kind == "article":
        pattern = "%" + q.replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
        rows = fetchall("""SELECT barcode, name FROM inventory_articles
            WHERE warehouse_id=:active_wh AND (lower(name) LIKE lower(:q) ESCAPE '!'
            OR lower(barcode) LIKE lower(:q) ESCAPE '!' OR lower(pn_barcode) LIKE lower(:q) ESCAPE '!'
            OR lower(item_barcode) LIKE lower(:q) ESCAPE '!')
            ORDER BY CASE WHEN barcode=:exact THEN 0 ELSE 1 END, lower(name), barcode LIMIT 16""",
                        dict(q=pattern, exact=q))
        return jsonify(items=[dict(key=r["barcode"], label=r["name"], hint=r["barcode"]) for r in rows])
    if kind != "contact":
        abort(400)
    items = []
    for key, p in records("contact").items():
        if all(any(word in p[k].casefold() for k in ("label", "first", "surname", "project", "reference", "place"))
               for word in q.casefold().split()):
            hint = " · ".join(filter(None, (p["reference"], p["place"], p["project"], key[:6])))
            items.append(dict(key=key, label=p["label"], hint=hint))
            if len(items) == 16:
                break
    return jsonify(items=items)


@work.route("/work/contacts/", defaults={"ref": ""}, methods=["GET", "POST"])
@work.route("/work/contacts/<ref>", methods=["GET", "POST"])
@login_required
def contacts(ref):
    access()
    person = read("contact", ref) if ref else None
    if ref and not person:
        abort(404)
    if request.method == "POST":
        try:
            if request.form.get("confirm") != "1":
                abort(400)
            op = request.form.get("action")
            with transaction():
                maintenance.lock()
                if not any(read("module", m) == "enabled" for m in ("loans", "use", "kits")):
                    abort(403)
                if ref:
                    person = read("contact", ref)
                    if not person or fingerprint(person) != request.form.get("revision"):
                        stale()
                    if op == "forget":
                        if not current_user.is_admin:
                            abort(403)
                        sync(ref, "")
                        for key in person["files"]:
                            remove("contact_file", key)
                        remove("contact", ref)
                    elif op == "save_contact":
                        for key in request.form.getlist("remove_file"):
                            if key not in person["files"]:
                                fail()
                            del person["files"][key]
                            remove("contact_file", key)
                        label = clean(request.form.get("owner"))
                        put("contact", ref, details(request.form, label, person["kind"], person["files"]))
                        sync(ref, label)
                    else:
                        abort(400)
                    _audit("contact_" + op, ref)
                elif op == "create_contact":
                    ref, _ = resolve(request.form)
                else:
                    abort(400)
            flash(tr("Salvato."), "ok")
            return redirect(url_for("work.contacts", ref="" if op == "forget" else ref), 303)
        except stock_codes.Conflict:
            abort(409)
        except ValueError:
            abort(400)
    links, old = [], set()
    for kind, key, item in entries():
        if ref and item.get("contact") == ref and kind in ("project", "use_log", "loans_log"):
            links.append((kind, key, item))
        if not ref and "contact" not in item:
            old.add(item.get("owner") or item["name"])
    return render_template("workshop/contacts.html", name="", ref=ref, person=person,
                           people={} if ref else records("contact"), legacy=sorted(old),
                           links=links, fp=fingerprint)


@work.get("/work/contacts/<ref>/files/<key>")
@login_required
def download_contact(ref, key):
    access()
    meta = read("contact", ref, {}).get("files", {}).get(key)
    if not meta:
        abort(404)
    body = read("contact_file", key)
    if not body:
        abort(404)
    response = send_file(io.BytesIO(base64.b64decode(body)), mimetype=meta["mime"],
                         download_name=meta["name"], as_attachment=True)
    response.headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response
