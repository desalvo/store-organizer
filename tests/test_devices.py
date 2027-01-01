import re
import sqlite3
import zipfile

from app import db
from app.backup import build_full_backup
from app.devices import COOKIE, digest

PROFILE = "/profile/devices"


def csrf(client, path=PROFILE):
    response = client.get(path)
    assert response.status_code == 200
    return re.search('name="csrf_token" value="([^"]+)"', response.text)[1]


def enroll(app, name="Mobile", days="30", username="admin"):
    app.config["SESSION_COOKIE_SECURE"] = True
    c = app.test_client()
    data = dict(
        username=username,
        password=username,
        csrf_token=csrf(c, "/login"),
        remember_days=days,
        device_name=name,
    )
    r = c.post("/login", data=data)
    assert r.status_code == 302
    token = c.get_cookie(COOKIE)
    if days not in ("7", "30", "90"):
        assert not token
        return
    assert (
        token.http_only
        and token.secure
        and token.same_site == "Lax"
        and token.max_age == int(days) * 86400
    )
    assert token.origin_only and token.path == "/"
    row = db.fetchone("SELECT * FROM device_logins WHERE verifier=:v", {"v": digest(token.value)})
    assert row and token.value not in str(row) and row["expires"] - row["created"] == token.max_age
    assert token.value not in c.get(PROFILE).text
    return c, row["uid"], token.value


def test_revoke_active_and_resumed_sessions(app):
    phone, uid, secret = enroll(app, "Telefono", "7")
    tablet, _, _ = enroll(app, "Tablet", "90")
    old = csrf(phone)
    phone.delete_cookie("session")
    assert csrf(phone) != old
    replay = app.test_client()
    replay.set_cookie(COOKIE, secret)
    token = csrf(replay)
    assert "Telefono" in tablet.get(PROFILE).text
    args = dict(confirm="1", uid=uid)
    assert tablet.post(PROFILE + "/revoke", data=args).status_code == 400
    args["csrf_token"] = csrf(tablet)
    assert tablet.post(PROFILE + "/revoke", data=args).status_code == 302
    assert phone.get(PROFILE).status_code == 302
    assert replay.post(PROFILE + "/revoke", data=dict(args, csrf_token=token)).status_code == 401
    assert not phone.get_cookie(COOKIE)
    assert "Telefono" not in tablet.get(PROFILE).text
    assert "Tablet" in tablet.get(PROFILE).text
    phone.set_cookie(COOKIE, secret)
    assert phone.get(PROFILE).status_code == 302


def test_device_scope_logout_and_expiry(app):
    c, uid, secret = enroll(app)
    db.upsert_user("reader", "Reader", "", "local", "reader", warehouse_ids=[1])
    r, _, _ = enroll(app, username="reader")
    assert uid not in r.get(PROFILE).text
    assert (
        r.post(PROFILE + "/revoke", data=dict(csrf_token=csrf(r), confirm="1", uid=uid)).status_code
        == 404
    )
    assert c.post("/logout", data=dict(csrf_token=csrf(c))).status_code == 302
    assert not c.get_cookie(COOKIE)
    c.set_cookie(COOKIE, secret)
    assert c.get(PROFILE).status_code == 302
    db.execute("UPDATE device_logins SET expires=0")
    assert r.get(PROFILE).status_code == 302
    enroll(app, days="30000")
    second, _, _ = enroll(app, username="reader")
    db.upsert_user("reader", "Reader", "", "local", "new-value", warehouse_ids=[1])
    assert second.get(PROFILE).status_code == 302


def test_secure_opt_in_and_tamper(app):
    c = app.test_client()
    c.post(
        "/login",
        data=dict(username="admin", password="admin", csrf_token=csrf(c, "/login"), remember_days="30"),
    )
    assert not c.get_cookie(COOKIE)
    mobile, _, _ = enroll(app)
    mobile.set_cookie(COOKIE, "x" * 43)
    assert mobile.get(PROFILE).status_code == 302
    mobile, _, _ = enroll(app)
    mobile.delete_cookie(COOKIE)
    assert mobile.get(PROFILE).status_code == 302


def test_backup_cannot_restore_sessions(app, tmp_path):
    c, uid, secret = enroll(app)
    with build_full_backup(strict=True) as archive, zipfile.ZipFile(archive) as z:
        assert "database/postgresql/device_logins.csv" not in z.namelist()
        if db.database_backend() == "sqlite":
            path = z.extract("database/store_organizer.sqlite3", tmp_path)
            with sqlite3.connect(path) as con:
                assert not con.execute("SELECT * FROM device_logins").fetchall()
    assert c.get(PROFILE).status_code == 200
    assert secret not in str(db.list_audit_logs())
