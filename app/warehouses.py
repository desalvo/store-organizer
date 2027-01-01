"""One authorised inventory per request, including requests resumed by devices."""

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import current_user, login_required

from . import db
from .database import database_backend, execute, fetchall, fetchone, maintenance_scope, transaction
from .i18n import tr
from .routes import _audit, require_admin

directory = Blueprint("directory", __name__)


def available():
    return fetchall(
        """SELECT id,name FROM warehouses w WHERE archived=0 AND
        (:admin=1 OR EXISTS (SELECT 1 FROM warehouse_access a
            WHERE a.user_id=:user AND a.warehouse_id=w.id)) ORDER BY id""",
        dict(admin=int(current_user.is_admin), user=int(current_user.id)),
    )


def select_active():
    g.warehouse_id = 0
    g.catalog_answers = {} if request.method == "GET" else None
    g.warehouse_choices = []
    if request.endpoint in {
        "static",
        "store_organizer.health",
        "store_organizer.ready",
        "store_organizer.login",
        "store_organizer.logout",
        "store_organizer.sso_login",
        "store_organizer.sso_callback",
    }:
        return
    if not current_user.is_authenticated:
        return
    g.warehouse_choices = available()
    previous = session.get("warehouse_id")
    allowed = {w["id"]: w for w in g.warehouse_choices}
    if not allowed:
        if session.pop("warehouse_id", None):
            session.pop("csrf_token", None)
        if request.blueprint == "devices":
            return
        msg = tr("Nessun magazzino assegnato. Contatta un amministratore.")
        if request.path.startswith("/api/"):
            return jsonify(error=msg), 403
        return render_template("unassigned.html", message=msg), 403
    if previous is not None and previous not in allowed:
        session.pop("csrf_token", None)
        session.pop("warehouse_id", None)
        if request.method not in ("GET", "HEAD") or request.path.startswith("/api/"):
            abort(403)
        return redirect(url_for("store_organizer.overview"))
    g.warehouse_id = previous or next(iter(allowed))
    g.warehouse = allowed[g.warehouse_id]
    if not previous:
        session["warehouse_id"] = g.warehouse_id
    supplied = request.headers.get("X-Store-Warehouse")
    if supplied is not None and supplied != str(g.warehouse_id):
        abort(409)


def init_app(app):
    from .warehouse_catalog import ChoiceNeeded, prompt

    app.register_error_handler(ChoiceNeeded, prompt)
    app.register_blueprint(directory)
    app.before_request(select_active)

    @app.after_request
    def private(response):
        if request.endpoint != "static" and current_user.is_authenticated:
            response.headers["Cache-Control"] = "private, no-store"
        return response


@directory.post("/warehouse/select")
@login_required
def choose():
    wid = request.form.get("warehouse_id", type=int)
    if wid not in {w["id"] for w in g.warehouse_choices}:
        abort(403)
    if wid != g.warehouse_id:
        session["warehouse_id"] = wid
        session.pop("csrf_token", None)
    return redirect(url_for("store_organizer.overview"))


@transaction()
def assign(user_id, ids):
    allowed = {w["id"] for w in fetchall("SELECT id FROM warehouses WHERE archived=0")}
    if not set(ids) <= allowed:
        raise ValueError(tr("Magazzino non disponibile."))
    execute("DELETE FROM warehouse_access WHERE user_id=:u", dict(u=user_id))
    for wid in sorted(set(ids)):
        execute(
            "INSERT INTO warehouse_access(user_id,warehouse_id) VALUES (:u,:w)", dict(u=user_id, w=wid)
        )


@transaction()
def manage(form):
    from .plugins.workshop import store

    query = "SELECT * FROM warehouses ORDER BY id"
    if database_backend() == "postgresql":
        query += " FOR UPDATE"
    rows = {r["id"]: r for r in fetchall(query)}
    action = form.get("action")
    if action == "access":
        user = db.get_user_by_id(form.get("user_id", type=int))
        if not user or user["is_admin"] or user["role"] == "admin":
            abort(400)
        ids = form.getlist("warehouse_id")
        if not all(i.isascii() and i.isdigit() and len(i) < 12 for i in ids):
            abort(400)
        assign(user["id"], [int(i) for i in ids])
        _audit("warehouse_access", user["username"], ",".join(ids))
        return
    wid = form.get("warehouse_id", type=int)
    if action != "create" and wid not in rows:
        abort(404)
    if action in ("create", "rename"):
        name = " ".join(form.get("name", "").split())
        norm = name.casefold()
        if (
            not name
            or len(name) > 100
            or any(r["norm"] == norm and (action == "create" or i != wid) for i, r in rows.items())
        ):
            raise ValueError(tr("Scegli un nome univoco da 1 a 100 caratteri."))
        if action == "create":
            wid = fetchone(
                "INSERT INTO warehouses(name,norm) VALUES (:n,:k) RETURNING id", dict(n=name, k=norm)
            )["id"]
            with maintenance_scope(wid):
                store.seed()
                db.ensure_default_category()
        else:
            execute("UPDATE warehouses SET name=:n,norm=:k WHERE id=:i", dict(n=name, k=norm, i=wid))
    elif action in ("archive", "restore"):
        archive = action == "archive"
        if archive and not any(i != wid and not r["archived"] for i, r in rows.items()):
            raise ValueError(tr("Deve rimanere attivo almeno un magazzino."))
        execute("UPDATE warehouses SET archived=:a WHERE id=:i", dict(a=int(archive), i=wid))
        if archive:
            execute("DELETE FROM warehouse_access WHERE warehouse_id=:i", dict(i=wid))
            if wid == g.warehouse_id:
                session.pop("warehouse_id", None)
                session.pop("csrf_token", None)
    else:
        abort(400)
    _audit("warehouse_" + action, str(wid))


@directory.route("/admin/warehouses", methods=["GET", "POST"])
@login_required
@require_admin
def admin():
    if request.method == "POST":
        try:
            manage(request.form)
            flash(tr("Modifiche salvate."), "ok")
        except ValueError as exc:
            flash(str(exc), "error")
        return redirect(url_for(".admin"))
    grants = {}
    for row in fetchall("SELECT user_id,warehouse_id FROM warehouse_access"):
        grants.setdefault(row["user_id"], set()).add(row["warehouse_id"])
    return render_template(
        "warehouses.html",
        warehouses=fetchall("SELECT * FROM warehouses ORDER BY id"),
        users=db.list_users(),
        grants=grants,
    )
