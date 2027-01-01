"""Revocable device credentials bound to short-lived Flask sessions."""

import hashlib
import secrets
import time
from datetime import datetime, timezone

from flask import Blueprint, abort, current_app, g, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from .auth import load_user
from .database import execute, fetchall, fetchone, transaction
from .db import get_config

devices = Blueprint("devices", __name__)
COOKIE = "__Host-so-device"
DAYS = ("7", "30", "90")


def enabled():
    return current_app.config["SESSION_COOKIE_SECURE"] and current_app.config.get("DEVICE_LOGIN", True)


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def enroll(user):
    from .routes import _audit

    days = request.form.get("remember_days", "")
    if not enabled() or days not in DAYS:
        return
    name = request.form.get("device_name", "").strip()[:64]
    if not name or not name.isprintable():
        name = "Store Organizer"
    secret = secrets.token_urlsafe(32)
    uid = secrets.token_hex(16)
    now = int(time.time())
    lifetime = int(days) * 86400
    with transaction():
        execute("DELETE FROM device_logins WHERE expires <= :now", {"now": now})
        execute(
            """INSERT INTO device_logins (uid,user_id,verifier,label,created,expires)
               VALUES (:uid,:owner,:digest,:label,:now,:expires)""",
            dict(
                uid=uid,
                owner=int(user.id),
                digest=digest(secret),
                label=name,
                now=now,
                expires=now + lifetime,
            ),
        )
        _audit("device_enroll", uid, days)
    session["device_id"] = uid
    g.device_cookie = (secret, lifetime)


def forget():
    uid = session.pop("device_id", None)
    if uid:
        execute(
            "DELETE FROM device_logins WHERE uid=:uid AND user_id=:owner",
            dict(uid=uid, owner=int(current_user.id)),
        )
    g.device_expire = True


def init_app(app):
    app.register_blueprint(devices)
    app.context_processor(lambda: {"device_login": enabled(), "device_days": DAYS})

    @app.before_request
    def check_device():
        if request.endpoint in ("static", "store_organizer.health", "store_organizer.ready"):
            return
        bound = session.get("device_id")
        secret = request.cookies.get(COOKIE)
        if not (bound or secret):
            return
        row = None
        if enabled() and secret and len(secret) == 43:
            row = fetchone(
                "SELECT uid,user_id FROM device_logins WHERE verifier=:v AND expires>:now",
                dict(v=digest(secret), now=int(time.time())),
            )
        user = load_user(str(row["user_id"])) if row else None
        if user and (
            user.auth_type not in {"local", "ldap"}
            or get_config(f"auth.{user.auth_type}.enabled", "1" if user.auth_type == "local" else "0")
            != "1"
        ):
            user = None
        if bound:
            if user and row["uid"] == bound and user.id == session.get("_user_id"):
                return
            session.clear()
            g.device_expire = True
            if request.method not in ("GET", "HEAD"):
                abort(401)
        elif not user:
            g.device_expire = True
        elif request.method == "GET" and not session.get("_user_id") and request.endpoint:
            # Never renew on writes, never extend absolute expiry, always rotate CSRF on resume.
            session.clear()
            session.permanent = True
            login_user(user, fresh=False)
            session["device_id"] = row["uid"]

    @app.after_request
    def set_device(response):
        if (
            request.endpoint == "devices.list_devices"
            or request.cookies.get(COOKIE)
            or getattr(g, "device_cookie", None)
        ):
            response.headers["Cache-Control"] = "private, no-store"
        if getattr(g, "device_cookie", None) and response.status_code == 302:
            secret, lifetime = g.device_cookie
            response.set_cookie(
                COOKIE, secret, max_age=lifetime, secure=True, httponly=True, samesite="Lax"
            )
        elif getattr(g, "device_expire", False):
            response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="Lax")
        return response


@devices.get("/profile/devices")
@login_required
def list_devices():
    rows = fetchall(
        """SELECT d.uid,d.label,d.created,d.expires FROM device_logins d
           WHERE d.user_id=:owner AND d.expires>:now ORDER BY d.created DESC""",
        dict(owner=int(current_user.id), now=int(time.time())),
    )
    for row in rows:
        for key in ("created", "expires"):
            row[key] = datetime.fromtimestamp(row[key], timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return render_template("devices.html", rows=rows, this_device=session.get("device_id"))


@devices.post("/profile/devices/revoke")
@login_required
def revoke():
    from .routes import _audit

    uid = request.form.get("uid", "")
    if request.form.get("confirm") != "1":
        abort(400)
    with transaction():
        if not execute(
            "DELETE FROM device_logins WHERE user_id=:owner AND uid=:uid",
            dict(owner=int(current_user.id), uid=uid),
        ).rowcount:
            abort(404)
        _audit("device_revoke", uid)
    if uid == session.get("device_id"):
        g.device_expire = True
        logout_user()
        session.clear()
        return redirect(url_for("store_organizer.login"))
    return redirect(url_for("devices.list_devices"))
