"""Bundled, data-only UI plugins. No inventory fields pass through the dictionaries."""
from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from flask import abort, g, has_request_context, redirect, render_template, request, url_for
from flask_login import login_required

from .. import db, maintenance
from ..database import fetchall, transaction

ROOT = Path(__file__).with_name("locales")
PREFIX = "language."
COOKIE = "so_language"


@lru_cache(maxsize=1)
def plugins():
    result = {}
    for path in sorted(ROOT.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("code") != path.stem or not re.fullmatch("[a-z]{2}", path.stem):
            raise ValueError(f"Incorrect locale identifier in {path.name}")
        result[path.stem] = data
    return dict(sorted(result.items(), key=lambda pair: (pair[0] != "it", pair[0])))


@dataclass
class Settings:
    states: dict
    active: dict
    default: str


def settings():
    values = {row["key"]: row["value"] for row in fetchall(
        "SELECT key,value FROM app_config WHERE key LIKE 'language.%'")}
    states = {code: values.get(PREFIX+code, "enabled") for code in plugins()}
    active = {code: plugins()[code]["name"] for code, state in states.items() if state == "enabled"}
    default = values.get(PREFIX+"default", "auto")
    return Settings(states, active, default if default in active else "auto")


@transaction()
def change(key, op, default=None):
    maintenance.lock()
    cfg = settings()
    if op == "default" and key == PREFIX+"default":
        if default != "auto" and default not in cfg.active:
            abort(400)
        db.set_config(PREFIX+"default", default)
        return
    code = key.removeprefix(PREFIX)
    if code not in cfg.states:
        abort(400)
    state = cfg.states[code]
    new_state = {("missing","install"):"disabled", ("disabled","enable"):"enabled",
                 ("enabled","disable"):"disabled", ("enabled","remove"):"missing",
                 ("disabled","remove"):"missing"}.get((state,op))
    if not new_state or (op == "remove" and request.form.get("confirm") != "1"):
        abort(400)
    if state == "enabled" and len(cfg.active) == 1:
        abort(409, description=tr("Mantieni attiva almeno una lingua."))
    if "enabled" in (state, new_state):
        from .workshop.store import put
        put("activation", key, True)
    db.set_config(key, new_state)
    if code == cfg.default and new_state != "enabled":
        db.set_config(PREFIX+"default", "auto")


def current():
    if "ui_locale" not in g:
        cfg = g.ui_settings = settings()
        preferred = request.cookies.get(COOKIE)
        if preferred in cfg.active:
            code = preferred
        elif cfg.default != "auto":
            code = cfg.default
        else:
            # Honor quality order even when a regional tag precedes an exact match.
            code = next(iter(cfg.active), "it")
            for tag, quality in request.accept_languages:
                base = tag.lower().replace("_", "-").split("-", 1)[0]
                if quality > 0 and base in cfg.active:
                    code = base
                    break
        g.ui_locale = code
    return g.ui_locale


def tr(message, *values):
    if has_request_context() and isinstance(message, str):
        message = plugins()[current()]["messages"].get(message, message)
    return message.format(*values) if values else message


def init_app(app):
    app.jinja_env.globals["tr"] = tr

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(409)
    def localized_error(error):
        if request.path.startswith(("/api/", "/static/")):
            return error
        titles = {400:"Richiesta non valida.", 403:"Operazione non consentita.",
                  404:"Pagina non trovata.", 409:"Operazione in conflitto con i dati attuali."}
        detail = error.description if error.description != type(error).description else ""
        return render_template("error.html", status=error.code, title=tr(titles[error.code]),
                               detail=tr(detail)), error.code

    @app.context_processor
    def language_context():
        code = current()
        pack = plugins()[code]
        return dict(ui_lang=code, ui_languages=g.ui_settings.active, language_default=g.ui_settings.default,
                    language_choice=request.cookies.get(COOKIE), language_catalog=pack["client"])

    @app.after_request
    def content_language(response):
        if "ui_locale" in g:
            response.headers["Content-Language"] = g.ui_locale
            response.vary.add("Accept-Language")
            response.vary.add("Cookie")
        return response

    @app.post("/language")
    @login_required
    def switch_language():
        code = request.form.get("language", "")
        if code != "default" and code not in settings().active:
            abort(400)
        target = request.form.get("next", "")
        if (not target.startswith("/") or target.startswith("//") or "\\" in target
                or any(ord(c) < 32 for c in target) or urlsplit(target).netloc):
            target = url_for("store_organizer.overview")
        response = redirect(target, 303)
        if code == "default":
            response.delete_cookie(COOKIE)
        else:
            response.set_cookie(COOKIE, code, max_age=31536000, secure=request.is_secure,
                                httponly=True, samesite="Lax")
        return response
