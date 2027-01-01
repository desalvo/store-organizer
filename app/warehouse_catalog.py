"""Explicit, exact-code catalogue reuse. Inventory and procurement stay local."""

import hmac
import json
from uuid import uuid4

from flask import abort, current_app, g, has_request_context, jsonify, request
from flask_login import current_user

from .catalog import normalize_barcode
from .database import database_backend, execute, fetchall, fetchone, warehouse_id
from .i18n import tr


class ChoiceNeeded(Exception):
    """Unwind the entire import, including any reserved local row."""

    def __init__(self, code, key, proposals):
        self.code, self.key, self.proposals = code, key, proposals


def prompt(exc):
    return (
        jsonify(
            error=tr("Codice presente in un altro magazzino. Scegli come proseguire."),
            code=exc.code,
            choice_key=exc.key,
            catalog_choice=exc.proposals,
            additional_choices=getattr(exc, "additional", []),
        ),
        409,
    )


def review_import(codes):
    """Ask about all pending duplicates before staging photos or writing rows."""
    missing = []
    reused = set()
    for code in dict.fromkeys(codes):
        try:
            if decide(code):
                reused.add(code)
        except ChoiceNeeded as conflict:
            missing.append(conflict)
    if missing:
        first = missing[0]
        first.additional = [
            dict(code=c.code, choice_key=c.key, catalog_choice=c.proposals) for c in missing[1:]
        ]
        raise first
    return reused


def _token(*values):
    message = json.dumps([current_user.get_id(), warehouse_id(), *values], sort_keys=True)
    return hmac.digest(current_app.secret_key.encode(), message.encode(), "sha256").hex()[:32]


def lock_code(code):
    if database_backend() == "postgresql":
        execute("SELECT pg_advisory_xact_lock(1483310963,hashtext(lower(:code)))", dict(code=code))


def decide(code, *, locked=False):
    """The client gets neither source identifiers nor operational metadata."""
    if not has_request_context() or not current_user.is_authenticated or not current_user.can_write:
        return None
    code = normalize_barcode(code)
    if not code:
        return None
    if not locked and fetchone(
        "SELECT 1 FROM articles WHERE warehouse_id=:active_wh AND barcode=:code", dict(code=code)
    ):
        return None
    key = _token(code)
    if getattr(g, "catalog_answers", None) is None:
        try:
            raw = request.headers.get("X-Catalog-Choices") or request.form.get("catalog_choices", "{}")
            g.catalog_answers = json.loads(raw)
            if not isinstance(g.catalog_answers, dict):
                abort(400)
        except (ValueError, RecursionError):
            abort(400)
    answer = g.catalog_answers.get(key)
    # Only a normalized primary code is sufficient. Never match names or partial text.
    rows = fetchall(
        """SELECT a.warehouse_id,a.barcode,a.name,a.brand,a.description,a.image_url
        FROM inventory_articles a JOIN warehouses w ON w.id=a.warehouse_id
        WHERE a.warehouse_id<>:active_wh AND w.archived=0 AND lower(a.barcode)=lower(:code)
        ORDER BY a.warehouse_id,a.barcode""",
        dict(code=code),
    )
    if not rows:
        if answer and answer != "new":
            abort(409)
        return None
    if answer == "new":
        return None
    proposals = {}
    for row in rows:
        token = _token(code, row)
        if answer == token:
            if locked:
                return link_source(row)
            return row
        identity = tuple(row[k] for k in ("name", "brand", "description", "image_url"))
        proposals.setdefault(identity, dict(token=token, name=row["name"], brand=row["brand"]))
    raise ChoiceNeeded(code, key, list(proposals.values()))


def link_source(row):
    """Called under the write transaction only. Changes representation, never stock."""
    params = dict(w=row["warehouse_id"], code=row["barcode"])
    query = "SELECT card_uid FROM articles WHERE warehouse_id=:w AND barcode=:code"
    if database_backend() == "postgresql":
        query += " FOR UPDATE"
    src = fetchone(query, params)
    fresh = fetchone(
        """SELECT warehouse_id,barcode,name,brand,description,image_url FROM inventory_articles
                        WHERE warehouse_id=:w AND barcode=:code""",
        params,
    )
    if not src or fresh != row:
        abort(409)
    if src["card_uid"]:
        return src["card_uid"]
    uid = uuid4().hex
    execute(
        """INSERT INTO catalog_cards(uid,name,brand,description,image_url)
        VALUES (:uid,:name,:brand,:description,:image_url)""",
        {k: v or "" for k, v in dict(row, uid=uid).items()},
    )
    execute(
        """UPDATE articles SET card_uid=:uid,name='',description='',image_url=''
        WHERE warehouse_id=:w AND barcode=:code""",
        dict(params, uid=uid),
    )
    return uid


def release_unused(uid):
    if uid:
        execute(
            """DELETE FROM catalog_cards WHERE uid=:uid AND NOT EXISTS
                (SELECT 1 FROM articles WHERE card_uid=:uid)""",
            dict(uid=uid),
        )
