from __future__ import annotations

from dataclasses import dataclass
from ldap3.core.exceptions import LDAPException
from ldap3.utils.conv import escape_filter_chars

from authlib.integrations.flask_client import OAuth
from flask import Flask, url_for
from flask_login import LoginManager, UserMixin, current_user
from ldap3 import ALL, Connection, Server
from werkzeug.security import check_password_hash

from .database import execute, transaction
from .db import get_config, get_user_by_id, get_user_by_username

login_manager = LoginManager()
login_manager.login_view = "store_organizer.login"
oauth = OAuth()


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
    except (LDAPException, OSError):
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
    server = Server(server_uri, get_info=ALL, connect_timeout=8)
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


def register_sso_client() -> None:
    if not sso_enabled():
        return
    name = "store_sso"
    if name in oauth._clients:
        return
    oauth.register(
        name=name,
        client_id=get_config("auth.sso.client_id"),
        client_secret=get_config("auth.sso.client_secret"),
        authorize_url=get_config("auth.sso.authorize_url"),
        access_token_url=get_config("auth.sso.token_url"),
        userinfo_endpoint=get_config("auth.sso.userinfo_endpoint"),
        client_kwargs={"scope": get_config("auth.sso.scope", "openid email profile")},
    )


def sso_login_redirect():
    register_sso_client()
    redirect_uri = url_for("store_organizer.sso_callback", _external=True)
    return oauth.store_sso.authorize_redirect(redirect_uri)


def handle_sso_callback() -> AppUser | None:
    if not sso_enabled():
        return None
    register_sso_client()
    token = oauth.store_sso.authorize_access_token()
    userinfo = token.get("userinfo")
    if not userinfo:
        response = oauth.store_sso.get(get_config("auth.sso.userinfo_endpoint"), token=token)
        response.raise_for_status()
        userinfo = response.json()
    username = userinfo.get("preferred_username") or userinfo.get("email") or userinfo.get("sub")
    if not username:
        return None
    display_name = userinfo.get("name") or username
    email = userinfo.get("email") or ""
    return _external_user(username, display_name, email, "sso", userinfo.get("sub"))


def admin_required():
    return current_user.is_authenticated and getattr(current_user, "is_admin", False)
