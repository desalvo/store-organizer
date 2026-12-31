from __future__ import annotations

import ssl
from dataclasses import dataclass
from threading import Lock
from urllib.parse import urlsplit

import requests
from authlib.common.errors import AuthlibBaseError
from ldap3.core.exceptions import LDAPException
from ldap3.utils.conv import escape_filter_chars

from authlib.integrations.flask_client import OAuth
from flask import Flask, url_for
from flask_login import LoginManager, UserMixin, current_user
from ldap3 import ALL, Connection, Server, Tls
from werkzeug.security import check_password_hash

from .database import execute, transaction
from .db import get_config, get_user_by_id, get_user_by_username
from .i18n import tr

login_manager = LoginManager()
login_manager.login_view = "store_organizer.login"
oauth = OAuth()
_sso_lock = Lock()


@dataclass
class AppUser(UserMixin):
    id: str
    username: str
    display_name: str
    email: str
    auth_type: str
    role: str
    is_admin_flag: bool
    active: bool = True

    @property
    def is_active(self) -> bool:
        return self.active

    @property
    def is_admin(self) -> bool:
        return self.role == "admin" or self.is_admin_flag

    @property
    def can_write(self) -> bool:
        return self.role in {"writer", "admin"} or self.is_admin

    @property
    def can_read(self) -> bool:
        return self.role in {"reader", "writer", "admin"} or self.is_admin


def user_from_row(row: dict | None) -> AppUser | None:
    if not row or not row.get("is_active", 1):
        return None
    return AppUser(
        id=str(row["id"]),
        username=row["username"],
        display_name=row.get("display_name") or row["username"],
        email=row.get("email") or "",
        auth_type=row.get("auth_type") or "local",
        role=row.get("role") or ("admin" if row.get("is_admin") else "reader"),
        is_admin_flag=bool(row.get("is_admin")),
        active=bool(row.get("is_active", 1)),
    )


@login_manager.user_loader
def load_user(user_id: str) -> AppUser | None:
    try:
        return user_from_row(get_user_by_id(int(user_id)))
    except Exception:
        return None


def init_auth(app: Flask) -> None:
    login_manager.init_app(app)
    oauth.init_app(app)


def authenticate_local(username: str, password: str) -> AppUser | None:
    if not username or not password or get_config("auth.local.enabled", "1") != "1":
        return None
    row = get_user_by_username(username)
    if not row or row.get("auth_type") != "local" or not row.get("is_active"):
        return None
    if check_password_hash(row.get("password_hash") or "", password):
        return user_from_row(row)
    return None


@transaction()
def _external_user(username, display_name, email, provider, subject):
    """Match both the configured login type and the bound directory identity."""
    if not username or not subject:
        return None
    params = {"username": username, "name": display_name, "email": email,
              "provider": provider, "subject": subject}
    execute("""
        INSERT INTO users (username, display_name, email, auth_type, external_id, role)
        VALUES (:username, :name, :email, :provider, :subject, 'reader')
        ON CONFLICT(username) DO NOTHING
    """, params)
    execute("""
        UPDATE users SET external_id=:subject WHERE username=:username AND auth_type=:provider
        AND is_active=1 AND COALESCE(external_id,'')=''
    """, params)
    row = get_user_by_username(username)
    if not row or row["auth_type"] != provider or row["external_id"] != subject:
        return None
    return user_from_row(row)


def authenticate_ldap(username: str, password: str) -> AppUser | None:
    if not username or not password:
        return None
    try:
        return _ldap_bind(username, password)
    except (LDAPException, OSError, ValueError):
        return None


def _ldap_bind(username, password):
    if get_config("auth.ldap.enabled") != "1":
        return None
    server_uri = get_config("auth.ldap.server_uri")
    user_base_dn = get_config("auth.ldap.user_base_dn")
    user_filter = get_config("auth.ldap.user_filter", "(uid={username})").replace("{username}", escape_filter_chars(username))
    bind_dn = get_config("auth.ldap.bind_dn")
    bind_password = get_config("auth.ldap.bind_password")
    if not server_uri or not user_base_dn:
        return None
    tls = Tls(validate=ssl.CERT_REQUIRED) if server_uri.lower().startswith("ldaps://") else None
    server = Server(server_uri, get_info=ALL, connect_timeout=8, tls=tls)
    with Connection(server, user=bind_dn or None, password=bind_password or None, auto_bind=True) as conn:
        if not conn.search(user_base_dn, user_filter, attributes=["cn", "mail", "uid"]):
            return None
        if len(conn.entries) != 1:
            return None
        entry = conn.entries[0]
        user_dn = entry.entry_dn
    with Connection(server, user=user_dn, password=password, auto_bind=True):
        display_name = str(getattr(entry, "cn", username))
        email = str(getattr(entry, "mail", ""))
        return _external_user(username, display_name, email, "ldap", user_dn)


def sso_enabled() -> bool:
    return get_config("auth.sso.enabled") == "1" and get_config("auth.sso.client_id") and get_config("auth.sso.client_secret")


def _sso_client():
    # Keep the returned client local to the request. Re-registering picks up
    # changes to credentials or endpoints on every Gunicorn worker.
    issuer = get_config("auth.sso.issuer").strip()
    scope = get_config("auth.sso.scope", "openid email profile")
    if issuer:
        if "openid" not in scope.split() or not _trusted_endpoint(issuer):
            raise ValueError(tr("Configurazione OIDC non valida."))
        endpoints = {"server_metadata_url": issuer.rstrip("/") + "/.well-known/openid-configuration"}
    else:
        endpoints = dict(authorize_url=get_config("auth.sso.authorize_url"),
                         access_token_url=get_config("auth.sso.token_url"),
                         userinfo_endpoint=get_config("auth.sso.userinfo_endpoint"))
    with _sso_lock:
        client = oauth.register(
            name="store_sso", client_id=get_config("auth.sso.client_id"),
            client_secret=get_config("auth.sso.client_secret"),
            client_kwargs={"scope": scope, "default_timeout": 10}, **endpoints,
        )
    if issuer:
        metadata = client.load_server_metadata()
        if metadata.get("issuer") != issuer or not all(
            _trusted_endpoint(metadata.get(key, ""))
            for key in ("authorization_endpoint", "token_endpoint", "jwks_uri")
        ):
            raise ValueError(tr("Metadati OIDC non validi."))
    return client, issuer


def _trusted_endpoint(url):
    parsed = urlsplit(url)
    return bool(parsed.hostname and parsed.username is None and not parsed.fragment and (
        parsed.scheme == "https" or (parsed.scheme == "http" and parsed.hostname in ("localhost", "127.0.0.1", "::1"))
    ))


_SSO_ERRORS = (AuthlibBaseError, requests.RequestException, ValueError, KeyError, TypeError, RuntimeError)


def sso_login_redirect():
    try:
        client, _ = _sso_client()
        redirect_uri = url_for("store_organizer.sso_callback", _external=True)
        return client.authorize_redirect(redirect_uri)
    except _SSO_ERRORS:
        return None


def handle_sso_callback() -> AppUser | None:
    if not sso_enabled():
        return None
    try:
        client, issuer = _sso_client()
        token = client.authorize_access_token()
        if issuer:
            # Authlib validates the signed token, including issuer, audience and nonce.
            # Do not accept an unverified "userinfo" field in the token response.
            if not token.get("id_token"):
                return None
            userinfo = token.get("userinfo")
            if not userinfo or userinfo.get("iss") != issuer:
                return None
        else:
            userinfo = token.get("userinfo")
            if not userinfo:
                response = client.get(get_config("auth.sso.userinfo_endpoint"), token=token,
                                      timeout=10, allow_redirects=False)
                response.raise_for_status()
                userinfo = response.json()
        if not isinstance(userinfo, dict):
            return None
        subject = userinfo.get("sub")
        username = userinfo.get("preferred_username") or userinfo.get("email") or subject
        if not isinstance(username, str) or not isinstance(subject, str) or not subject:
            return None
        identity = issuer + "|" + subject if issuer else subject
        return _external_user(username, userinfo.get("name") or username, userinfo.get("email") or "",
                              "sso", identity)
    except _SSO_ERRORS:
        return None


def admin_required():
    return current_user.is_authenticated and getattr(current_user, "is_admin", False)
