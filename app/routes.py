from __future__ import annotations

from functools import wraps
import json
import os
import re
import uuid
from defusedxml import ElementTree as ET
from pathlib import Path
from urllib.parse import quote_plus, unquote, urljoin, urlparse, parse_qs

from flask import Blueprint, g, session, current_app, flash, jsonify, redirect, render_template, request, send_file, send_from_directory, url_for, abort, Response
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.utils import secure_filename
import requests

from .auth import admin_required, authenticate_ldap, authenticate_local, handle_sso_callback, sso_enabled, sso_login_redirect
from .backup import build_full_backup
from . import maintenance, labels, vision, inventree_inventory, db
from .database import fetchall, fetchone, transaction
from sqlalchemy.exc import SQLAlchemyError
from .catalog import Catalog, Article, normalize_barcode
from .code_utils import extract_gtins, parse_code_payload
from .db import (
    add_audit_log,
    add_batch_document,
    assign_article_categories,
    create_article_batch,
    delete_article,
    delete_category,
    delete_brand,
    delete_article_batch,
    get_article as db_get_article,
    get_article_batch,
    get_config,
    get_batch_document,
    get_brand,
    get_brand_summary,
    upsert_brand,
    import_articles,
    label_stock,
    list_articles,
    group_articles,
    list_categories,
    list_config,
    list_users,
    list_migrations,
    list_audit_logs,
    list_brands,
    set_config,
    update_article_details,
    update_article_quantity,
    update_article_batch,
    update_brand_metadata,
    upsert_article,
    upsert_category,
    upsert_user,
)
from .paths import project_path
from .plugins import PluginManager, registry
from .metadata import APP_BUILD, APP_CREATOR, APP_LICENSE, APP_NAME, APP_VERSION

bp = Blueprint("store_organizer", __name__)
catalog = Catalog()
plugin_manager = PluginManager()


def require_admin(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not admin_required():
            if request.path.startswith("/api/"):
                return jsonify(error="Ruolo Admin richiesto."), 403
            flash("Accesso amministrativo richiesto.", "error")
            return redirect(url_for("store_organizer.index"))
        return view(*args, **kwargs)
    return wrapped


def require_writer(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated or not getattr(current_user, "can_write", False):
            if request.path.startswith("/api/"):
                return jsonify(error="Ruolo Writer o Admin richiesto."), 403
            flash("Ruolo Writer o Admin richiesto per modificare il magazzino.", "error")
            return redirect(url_for("store_organizer.index"))
        return view(*args, **kwargs)
    return wrapped


def _seed_local_catalog() -> None:
    # I dati dimostrativi non vengono caricati automaticamente in produzione.
    # Impostare SO_SEED_SAMPLE_ARTICLES=1 solo per demo o test locali espliciti.
    if os.environ.get("SO_SEED_SAMPLE_ARTICLES", "0").strip().lower() not in {"1", "true", "yes", "on"}:
        return
    for item in catalog.all():
        article = Article(**{k: item.get(k, "") for k in Article.__dataclass_fields__})
        upsert_article(article, source="catalogo locale")



def _is_plugin_enabled(name: str, plugin_type: str | None = None) -> bool:
    for plugin in plugin_manager.list_plugins():
        if plugin.get("name") == name and (plugin_type is None or plugin.get("type") == plugin_type):
            return bool(plugin.get("enabled"))
    return False


@bp.app_context_processor
def inject_navigation_flags():
    return {
        "inventree_plugin_enabled": _is_plugin_enabled("inventree", "import"),
        "google_web_plugin_enabled": _is_plugin_enabled("google_web_search", "lookup"),
    }



def _category_tree(categories: list[dict]) -> list[dict]:
    by_parent: dict[object, list[dict]] = {}
    nodes = []
    for category in categories:
        item = dict(category)
        item["children"] = []
        nodes.append(item)
        by_parent.setdefault(item.get("parent_id") or None, []).append(item)
    by_id = {item["id"]: item for item in nodes}
    roots = []
    for item in nodes:
        parent_id = item.get("parent_id")
        if parent_id and parent_id in by_id:
            by_id[parent_id]["children"].append(item)
        else:
            roots.append(item)
    def sort_nodes(items):
        items.sort(key=lambda x: str(x.get("name") or "").lower())
        for child in items:
            sort_nodes(child["children"])
    sort_nodes(roots)
    return roots


def _parse_page_size(prefix: str, default: int = 10) -> int:
    raw = (request.args.get(prefix) or "").strip()
    if not raw:
        legacy_mode = (request.args.get(f"{prefix}_mode") or "").strip()
        raw = (request.args.get(f"{prefix}_custom") or "").strip() if legacy_mode == "custom" else legacy_mode
    try:
        return max(1, min(100, int(raw or default)))
    except (TypeError, ValueError):
        return default


def _positive_int_arg(name: str, default: int = 1) -> int:
    try:
        return max(1, int(request.args.get(name, default)))
    except (TypeError, ValueError):
        return default


def _google_search_link_for(query: str, lookup_type: str = "manual") -> dict:
    template = next((row["value"] for row in list_config("providers") if row["key"] == "provider.google_web.query_template"), "{raw} product") or "{raw} product"
    base_url = next((row["value"] for row in list_config("providers") if row["key"] == "provider.google_web.base_url"), "https://www.google.com/search?q={query}") or "https://www.google.com/search?q={query}"
    google_query = template.format(raw=query, value=query, type=lookup_type)
    search_url = base_url.format(query=quote_plus(google_query), raw=quote_plus(query), value=quote_plus(query), type=quote_plus(lookup_type))
    return {"query": google_query, "search_url": search_url}


def _config_bool(key: str, default: str = "0") -> bool:
    return get_config(key, default) == "1"


def _config_int(key: str, default: int, minimum: int = 0, maximum: int = 20) -> int:
    try:
        return max(minimum, min(maximum, int(get_config(key, str(default)) or default)))
    except (TypeError, ValueError):
        return default


def _candidate_urls_from_google_html(html: str, limit: int = 5) -> list[str]:
    urls: list[str] = []
    patterns = [r'href="/url\?q=([^"&]+)', r'href="(https?://[^"#]+)"']
    for pattern in patterns:
        for match in re.finditer(pattern, html or "", flags=re.IGNORECASE):
            url = unquote(match.group(1))
            parsed = urlparse(url)
            if not parsed.scheme or not parsed.netloc or "google." in parsed.netloc:
                continue
            if url not in urls:
                urls.append(url)
                if len(urls) >= limit:
                    return urls
    return urls


def _google_find_ean_candidates(name: str) -> list[dict]:
    if not _is_plugin_enabled("google_web_search", "lookup") or not _config_bool("provider.google_web.extract_ean_enabled", "1"):
        return []
    max_pages = _config_int("provider.google_web.max_result_pages", 3, minimum=0, maximum=10)
    candidates: list[dict] = []
    seen_codes: set[str] = set()
    seen_urls: set[str] = set()

    def add_codes(text: str, source: str, url: str = "") -> None:
        for code in extract_gtins(text or "", limit=10):
            if code not in seen_codes:
                seen_codes.add(code)
                candidates.append({"code": code, "source": source, "url": url})

    try:
        query = f"{name} EAN OR GTIN OR UPC barcode"
        response = requests.get(
            "https://www.google.com/search",
            params={"q": query, "num": str(max(5, max_pages)), "hl": "it"},
            timeout=6,
            headers={"User-Agent": os.getenv("SO_USER_AGENT", "StoreOrganizer/1.0")},
        )
        response.raise_for_status()
        html = response.text[:800000]
        add_codes(html, "google_results")
        for url in _candidate_urls_from_google_html(html, limit=max_pages):
            if url in seen_urls:
                continue
            seen_urls.add(url)
            try:
                page = requests.get(url, timeout=6, headers={"User-Agent": os.getenv("SO_USER_AGENT", "StoreOrganizer/1.0")})
                content_type = page.headers.get("content-type", "")
                if page.status_code >= 400 or (content_type and "text" not in content_type and "html" not in content_type and "json" not in content_type):
                    continue
                add_codes(page.text[:800000], "google_result_page", url)
                if candidates:
                    break
            except Exception as exc:  # network pages are best-effort only
                current_app.logger.debug("Google result page scan failed for %s: %s", url, exc)
        return candidates
    except requests.RequestException as exc:
        current_app.logger.debug("Google EAN search failed for %s: %s", name, exc)
        return candidates
    return candidates


def _lookup_and_persist_barcode(barcode: str) -> tuple[dict | None, list[dict], str]:
    local_article = db_get_article(db.resolve_article_code(barcode))
    if local_article:
        return local_article, [{"found": True, "source": "database locale"}], "database locale"
    if not getattr(current_user, "can_write", False):
        return None, [], ""
    _parsed, external_results = plugin_manager.lookup(barcode)
    first_match = next((result for result in external_results if result.found and result.article), None)
    if first_match is None:
        return None, [result.to_dict() for result in external_results], ""
    if request.method != "POST":
        return first_match.article.__dict__, [result.to_dict() for result in external_results], first_match.source
    article_to_save = _localize_article_image_for_article(first_match.article)
    upsert_article(article_to_save, source=first_match.source, raw_payload=first_match.raw_payload)
    saved = db_get_article(article_to_save.barcode) or article_to_save.__dict__
    return saved, [result.to_dict() for result in external_results], first_match.source


def _absolute_url(base: str, candidate: str) -> str:
    if not candidate:
        return ""
    return urljoin(base, candidate)


def _extract_logo_from_url(url: str) -> str:
    try:
        response = requests.get(url, timeout=5, headers={"User-Agent": os.getenv("SO_USER_AGENT", "StoreOrganizer/1.0")})
        response.raise_for_status()
        html = response.text[:500000]
    except Exception:
        return ""
    patterns = [
        r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)',
        r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']',
        r'<link[^>]+rel=["\'][^"\']*(?:icon|apple-touch-icon)[^"\']*["\'][^>]+href=["\']([^"\']+)',
        r'<link[^>]+href=["\']([^"\']+)["\'][^>]+rel=["\'][^"\']*(?:icon|apple-touch-icon)[^"\']*["\']',
    ]
    for pattern in patterns:
        match = re.search(pattern, html, flags=re.IGNORECASE)
        if match:
            return _absolute_url(url, match.group(1))
    return ""


def _google_brand_candidates(brand: str) -> list[dict]:
    query = f"{brand} sito ufficiale logo"
    candidates: list[dict] = []
    try:
        response = requests.get(
            "https://www.google.com/search",
            params={"q": query, "num": "5", "hl": "it"},
            timeout=5,
            headers={"User-Agent": os.getenv("SO_USER_AGENT", "StoreOrganizer/1.0")},
        )
        response.raise_for_status()
        html = response.text
        for match in re.finditer(r'href="/url\?q=([^"&]+)', html):
            url = parse_qs("q=" + match.group(1)).get("q", [""])[0]
            parsed = urlparse(url)
            if not parsed.scheme or "google." in parsed.netloc:
                continue
            if any(item["url"] == url for item in candidates):
                continue
            candidates.append({"title": parsed.netloc.replace("www.", ""), "url": url, "logo_url": ""})
            if len(candidates) >= 5:
                break
    except requests.RequestException as exc:
        current_app.logger.debug("Google brand search failed for %s: %s", brand, exc)
    return candidates


def _audit(action: str, target: str = "", details: str = "") -> None:
    actor = getattr(current_user, "username", "") if current_user.is_authenticated else "anonymous"
    # Do not keep request headers, submitted credentials, filenames or arbitrary URLs.
    if action in {"brand_update", "brand_refresh", "brand_confirm", "article_manual_create", "category_upsert"}:
        details = ""
    if action == "login_failure":
        target = ""
    add_audit_log(actor, action, target, details)
    g.audited = True


@bp.get("/")
@login_required
def index():
    query = request.args.get("q", "").strip()
    min_qty_raw = request.args.get("min_qty", "").strip()
    min_quantity = None
    if min_qty_raw:
        try:
            min_quantity = int(min_qty_raw)
        except ValueError:
            min_quantity = None

    category_page_size = _parse_page_size("category_page_size", 10)
    article_page_size = _parse_page_size("article_page_size", 10)
    category_page = _positive_int_arg("category_page", 1)

    # Share the same hydrated rows between the catalog and category management.
    articles = list_articles(query, min_quantity=min_quantity)
    producer = request.args.get("producer", "").strip()
    if producer:
        articles = [a for a in articles if producer in db.brand_names(a)]
    total_found = len(articles)
    selected = request.args.get("category", "")
    categories = list_categories()
    branches = {str(c["id"]): dict(id=str(c["id"]), name=c["name"], path=c["path"],
                                    parent=str(c["parent_id"] or ""), count=0) for c in categories}
    if any(not a["categories"] for a in articles):
        branches["uncategorized"] = dict(id="uncategorized", name="Senza categoria",
                                         path="Senza categoria", parent="", count=0)
    filtered = []
    for article in articles:
        membership = set()
        for cat in article["categories"] or [{"id": "uncategorized"}]:
            node = str(cat["id"])
            while node in branches and node not in membership:
                membership.add(node)
                branches[node]["count"] += 1
                node = branches[node]["parent"]
        if not selected or selected in membership:
            filtered.append(article)
    articles = filtered
    all_groups = group_articles(articles)
    if selected:
        def in_selection(group):
            node = str(group["id"])
            seen = set()
            while node in branches and node not in seen:
                if node == selected:
                    return True
                seen.add(node)
                node = branches[node]["parent"]
            return False
        all_groups = [group for group in all_groups if in_selection(group)]
    page_size = 24
    pages = max(1, (len(articles) + page_size - 1) // page_size)
    page = min(pages, _positive_int_arg("page", 1))
    view = "list" if request.args.get("view") == "list" else "grid"

    total_categories = len(all_groups)
    total_category_pages = max(1, (total_categories + category_page_size - 1) // category_page_size)
    category_page = min(category_page, total_category_pages)
    start = (category_page - 1) * category_page_size
    groups = all_groups[start:start + category_page_size]
    for group in groups:
        total_articles = len(group.get("articles", []))
        group["article_total"] = total_articles
        group["articles"] = group.get("articles", [])[:article_page_size]
        group["article_hidden"] = max(0, total_articles - len(group["articles"]))

    def inventory_url(**changes):
        args = dict(q=query, min_qty=min_qty_raw, category=selected, producer=producer, view=view, page=page,
                    category_page=category_page, category_page_size=category_page_size,
                    article_page_size=article_page_size)
        args.update(changes)
        return url_for("store_organizer.index", **{k: v for k, v in args.items() if v != ""})

    return render_template(
        "index.html",
        inventory_url=inventory_url,
        total_found=total_found,
        total=len(articles),
        page=page, pages=pages, view=view,
        articles=articles[(page - 1) * page_size:page * page_size],
        filters=list(branches.values()), selected=selected, producer=producer,
        selected_path=branches.get(selected, {}).get("path", ""),
        vision_enabled=labels.vision_enabled(), vision_destination=vision.destination(),
        vision_revision=vision.config()["revision"],
        groups=groups,
        categories=categories,
        query=query,
        min_qty=min_qty_raw,
        pagination={
            "category_page": category_page,
            "category_page_size": category_page_size,
            "total_categories": total_categories,
            "total_category_pages": total_category_pages,
            "article_page_size": article_page_size,
        },
    )


@bp.get("/articles/new")
@login_required
@require_writer
def article_lookup_page():
    return render_template("article_lookup.html", categories=list_categories(), vision_enabled=labels.vision_enabled(),
                           vision_destination=vision.destination(), vision_revision=vision.config()["revision"])


@bp.get("/classifications")
@login_required
@require_writer
def classifications_page():
    categories = list_categories()
    return render_template("classifications.html", categories=categories, category_tree=_category_tree(categories))


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("store_organizer.index"))
    error = ""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = authenticate_local(username, password) or authenticate_ldap(username, password)
        if user:
            session.clear()
            session.permanent = True
            login_user(user)
            _audit("login_success", username)
            return redirect(url_for("store_organizer.index"))
        _audit("login_failure", username)
        error = "Credenziali non valide o utente disabilitato."
    return render_template("login.html", error=error, sso_enabled=sso_enabled())


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    session.clear()
    return redirect(url_for("store_organizer.login"))


@bp.get("/login/sso")
def sso_login():
    if not sso_enabled():
        flash("SSO non configurato.", "error")
        return redirect(url_for("store_organizer.login"))
    response = sso_login_redirect()
    if response is None:
        flash("Impossibile avviare SSO. Verifica le impostazioni del provider.", "error")
        return redirect(url_for("store_organizer.login"))
    return response


@bp.get("/auth/sso/callback")
def sso_callback():
    user = handle_sso_callback()
    if user:
        session.clear()
        session.permanent = True
        login_user(user)
        return redirect(url_for("store_organizer.index"))
    flash("Login SSO non riuscito.", "error")
    return redirect(url_for("store_organizer.login"))


@bp.get("/health")
def health():
    return jsonify({"status": "ok", "service": "Store Organizer"})


@bp.get("/ready")
def ready():
    try:
        fetchone("SELECT version FROM app_schema_migrations LIMIT 1")
    except SQLAlchemyError:
        return jsonify(status="unavailable"), 503
    return jsonify(status="ok")


@transaction()
def _save_fields(groups):
    for group in groups:
        for field in group["fields"]:
            key = field["key"]
            if field["secret"] and request.form.get("clear." + key) == "1":
                set_config(key, "")
            elif key in request.form and (not field["secret"] or request.form[key]):
                set_config(key, request.form[key])


@bp.get("/admin/vision/status")
@login_required
@require_admin
def admin_vision_status():
    return jsonify(**vision.dashboard(), enabled=vision.enabled())


@bp.route("/admin/vision", methods=["GET", "POST"])
@login_required
@require_admin
def admin_vision():
    cfg = vision.config()
    if request.method == "POST":
        op = request.form.get("action")
        if op == "test":
            if request.form.get("revision") != cfg["revision"] or not vision.enabled():
                flash("Configurazione cambiata o servizio non pronto.", "error")
            else:
                try:
                    import base64
                    import cv2
                    import numpy as np
                    image = np.full((220, 660), 255, np.uint8)
                    cv2.putText(image, "SKU: SO457", (32, 132), cv2.FONT_HERSHEY_SIMPLEX, 2, 0, 4)
                    encoded = base64.b64encode(cv2.imencode(".jpg", image)[1]).decode()
                    result = vision.analyze([encoded])
                    found = any(isinstance(v, str) and "SO457" in v.upper() for v in result.values())
                    flash("Prova riuscita. Letto SO457." if found else "Risposta ricevuta, codice SO457 non riconosciuto.",
                          "success" if found else "error")
                    _audit("vision_test", cfg["provider"])
                except (requests.RequestException, KeyError, ValueError, TypeError, IndexError, AttributeError, RecursionError):
                    flash("Prova fallita. Controlla modello, URL, credenziali e timeout.", "error")
        else:
            try:
                vision.configure(request.form)
            except ValueError as exc:
                flash(str(exc), "error")
            except OSError:
                flash("Impossibile scrivere sul volume dati.", "error")
            else:
                _audit("vision_" + op, cfg["provider"])
                flash("Preferenze salvate. Controlla lo stato del motore.", "success")
        return redirect(url_for("store_organizer.admin_vision"))
    names = {k: v for k, v in vision.PROVIDERS.items() if k != "embedded" and
             (k != "system" or vision.system_enabled())}
    selected = request.args.get("profile", cfg["provider"])
    if selected not in names:
        selected = "ollama"
    return render_template("admin_vision.html", cfg=cfg, info=vision.dashboard(),
                           providers=names, selected=selected, cloud=vision.CLOUD,
                           profile=cfg["profiles"].get(selected, {}), models=vision.MODELS,
                           destination=vision.destination(), available=vision.enabled())


@bp.get("/admin")
@login_required
@require_admin
def admin_home():
    return render_template("admin.html")


@bp.route("/admin/auth", methods=["GET", "POST"])
@login_required
@require_admin
def admin_auth_config():
    groups = _auth_config_groups()
    if request.method == "POST":
        _save_fields(groups)
        _audit("config_update", "authentication")
        flash("Configurazione autenticazione salvata.", "ok")
        return redirect(url_for("store_organizer.admin_auth_config"))
    return render_template("admin_auth.html", groups=groups)


def _auth_config_groups() -> list[dict]:
    values = {row["key"]: row for row in list_config("authentication")}

    def field(key: str, label: str, help_text: str, boolean: bool = False, secret: bool = False) -> dict:
        row = values.get(key, {})
        return {
            "key": key,
            "label": label,
            "help": help_text,
            "value": str(row.get("value", "")),
            "boolean": boolean,
            "secret": bool(secret or row.get("is_secret")),
        }

    return [
        {
            "title": "Utenti locali",
            "kind": "Autenticazione interna",
            "description": "Gestisce l'accesso tramite utenti salvati nel database locale dell'applicazione.",
            "badge": "locale",
            "fields": [field("auth.local.enabled", "Stato", "Abilita o disabilita il login con utenti locali.", boolean=True)],
        },
        {
            "title": "LDAP",
            "kind": "Directory aziendale",
            "description": "Parametri per autenticare utenti già presenti in una directory LDAP esterna.",
            "badge": "directory",
            "fields": [
                field("auth.ldap.enabled", "Stato", "Abilita o disabilita LDAP.", boolean=True),
                field("auth.ldap.server_uri", "Server URI", "Esempio: ldap://ldap.example.org oppure ldaps://ldap.example.org"),
                field("auth.ldap.bind_dn", "Bind DN", "DN tecnico usato per cercare gli utenti."),
                field("auth.ldap.bind_password", "Bind password", "Password del Bind DN.", secret=True),
                field("auth.ldap.user_base_dn", "Base DN utenti", "Radice LDAP sotto cui cercare gli utenti."),
                field("auth.ldap.user_filter", "Filtro utenti", "Filtro LDAP, ad esempio (uid={username})."),
            ],
        },
        {
            "title": "SSO / OIDC",
            "kind": "Single Sign-On",
            "description": "Parametri OpenID Connect per delegare l'autenticazione a un Identity Provider esterno.",
            "badge": "oidc",
            "fields": [
                field("auth.sso.enabled", "Stato", "Abilita o disabilita SSO/OIDC.", boolean=True),
                field("auth.sso.provider_name", "Nome provider", "Nome visualizzato nella schermata di login."),
                field("auth.sso.client_id", "Client ID", "Client ID rilasciato dal provider OIDC."),
                field("auth.sso.client_secret", "Client secret", "Client secret rilasciato dal provider OIDC.", secret=True),
                field("auth.sso.issuer", "Issuer OIDC", "URL esatto dell’issuer. Se presente, gli endpoint vengono rilevati automaticamente e sostituiscono quelli manuali."),
                field("auth.sso.authorize_url", "Authorize URL", "Endpoint di autorizzazione."),
                field("auth.sso.token_url", "Token URL", "Endpoint token."),
                field("auth.sso.userinfo_endpoint", "UserInfo endpoint", "Endpoint UserInfo OIDC."),
                field("auth.sso.scope", "Scope", "Scope richiesti, ad esempio openid email profile."),
            ],
        },
    ]


@bp.route("/admin/providers", methods=["GET", "POST"])
@login_required
@require_admin
def admin_providers_config():
    groups = _provider_config_groups()
    if request.method == "POST":
        _save_fields(groups)
        _audit("config_update", "providers")
        flash("Configurazione provider salvata.", "ok")
        return redirect(url_for("store_organizer.admin_providers_config"))
    return render_template("admin_providers.html", groups=groups)


def _provider_config_groups() -> list[dict]:
    values = {row["key"]: row for row in list_config("providers")}

    def field(key: str, label: str, help_text: str, boolean: bool = False, secret: bool = False) -> dict:
        row = values.get(key, {})
        return {
            "key": key,
            "label": label,
            "help": help_text,
            "value": str(row.get("value", "")),
            "boolean": boolean,
            "secret": bool(secret or row.get("is_secret")),
        }

    return [
        {
            "title": "Wikidata GTIN",
            "kind": "Tecnologia / conoscenza aperta",
            "description": "Provider libero basato su Wikidata e proprietà GTIN. Può trovare articoli tecnologici noti, dispositivi, libri e prodotti documentati nella knowledge base.",
            "badge": "free · no key",
            "free": True,
            "fields": [field("provider.wikidata.enabled", "Stato", "Abilita o disabilita il lookup libero su Wikidata.", boolean=True)],
        },
        {
            "title": "Open EAN/GTIN Database",
            "kind": "Database barcode aperto",
            "description": "Database collaborativo EAN/GTIN interrogabile tramite HTTP. Utile come provider generalista anche per articoli non alimentari.",
            "badge": "free / queryid",
            "free": True,
            "fields": [
                field("provider.opengtindb.enabled", "Stato", "Abilita o disabilita Open EAN/GTIN Database.", boolean=True),
                field("provider.opengtindb.queryid", "Query ID", "Identificativo API OpenGTINDB. Il valore 400000000 è il test id pubblico indicato dai wrapper della community."),
            ],
        },
        {
            "title": "UPCitemdb",
            "kind": "Retail generalista",
            "description": "Endpoint trial pubblico per UPC/EAN. Spesso utile per elettronica consumer e prodotti retail internazionali.",
            "badge": "trial pubblico",
            "free": True,
            "fields": [field("provider.upcitemdb.enabled", "Stato", "Abilita o disabilita UPCitemdb.", boolean=True)],
        },
        {
            "title": "BarcodeFinder API",
            "kind": "UPC/EAN free configurabile",
            "description": "Provider UPC/EAN pubblico/free con risposta JSON quando disponibile. L'endpoint è configurabile perché la documentazione pubblica può evolvere; il template usa {barcode} come segnaposto.",
            "badge": "free · UPC/EAN · JSON",
            "free": True,
            "fields": [
                field("provider.barcodefinder.enabled", "Stato", "Abilita o disabilita il lookup automatico BarcodeFinder API.", boolean=True),
                field("provider.barcodefinder.endpoint", "Endpoint", "Template endpoint. Variabili disponibili: {barcode}, {upc}, {gtin}."),
            ],
        },
        {
            "title": "BarcodeFinder Web",
            "kind": "UPC/EAN free manuale",
            "description": "Link manuale al motore gratuito BarcodeFinder per verifiche UPC/EAN/GTIN senza chiave e senza scraping.",
            "badge": "free · no key · manuale",
            "free": True,
            "fields": [
                field("provider.barcodefinder_web.enabled", "Stato", "Mostra il link manuale BarcodeFinder tra i risultati lookup.", boolean=True),
                field("provider.barcodefinder_web.url", "URL ricerca", "Template URL. Variabili disponibili: {barcode}, {upc}, {gtin}."),
            ],
        },
        {
            "title": "ShoppingScraper GTIN Free",
            "kind": "UPC/EAN free manuale",
            "description": "Link al tool gratuito ShoppingScraper GTIN, utile come verifica manuale con quota gratuita pubblica limitata.",
            "badge": "free quota · no key · manuale",
            "free": True,
            "fields": [
                field("provider.shoppingscraper.enabled", "Stato", "Mostra il link manuale ShoppingScraper GTIN tra i risultati lookup.", boolean=True),
                field("provider.shoppingscraper.url", "URL ricerca", "Template URL. Variabili disponibili: {barcode}, {upc}, {gtin}."),
            ],
        },
        {
            "title": "Dynamsoft UPC/EAN Lookup",
            "kind": "UPC/EAN free manuale",
            "description": "Link al tool gratuito Dynamsoft UPC/EAN Lookup, utile per verificare nome, produttore e immagine senza chiave API.",
            "badge": "free · no key · manuale",
            "free": True,
            "fields": [
                field("provider.dynamsoft.enabled", "Stato", "Mostra il link manuale Dynamsoft UPC/EAN tra i risultati lookup.", boolean=True),
                field("provider.dynamsoft.url", "URL ricerca", "Template URL. Variabili disponibili: {barcode}, {upc}, {gtin}."),
            ],
        },
        {
            "title": "EAN-Search.org",
            "kind": "EAN/GTIN free manuale",
            "description": "Link manuale al database EAN-Search.org, utile per verificare EAN, GTIN, UPC e ISBN senza scraping.",
            "badge": "free · no key · manuale",
            "free": True,
            "fields": [
                field("provider.eansearch.enabled", "Stato", "Mostra il link manuale EAN-Search.org tra i risultati lookup.", boolean=True),
                field("provider.eansearch.url", "URL ricerca", "Template URL. Variabili disponibili: {barcode}, {ean}, {upc}, {gtin}."),
            ],
        },
        {
            "title": "Scanbot EAN/UPC Lookup",
            "kind": "EAN/UPC free manuale",
            "description": "Link manuale al tool gratuito Scanbot per ottenere nome prodotto, produttore e immagine quando disponibili.",
            "badge": "free · no key · manuale",
            "free": True,
            "fields": [
                field("provider.scanbot.enabled", "Stato", "Mostra il link manuale Scanbot EAN/UPC tra i risultati lookup.", boolean=True),
                field("provider.scanbot.url", "URL ricerca", "Template URL. Variabili disponibili: {barcode}, {ean}, {upc}, {gtin}."),
            ],
        },
        {
            "title": "Verified by GS1",
            "kind": "GS1 free manuale",
            "description": "Link manuale al servizio GS1 per verificare GTIN/EAN/UPC e dati aziendali disponibili.",
            "badge": "free · ufficiale · manuale",
            "free": True,
            "fields": [
                field("provider.gs1_verified.enabled", "Stato", "Mostra il link manuale Verified by GS1 tra i risultati lookup.", boolean=True),
                field("provider.gs1_verified.url", "URL ricerca", "Template URL. Variabili disponibili: {barcode}, {ean}, {upc}, {gtin}."),
            ],
        },
        {
            "title": "Go-UPC Web",
            "kind": "EAN/UPC manuale",
            "description": "Link manuale a Go-UPC per cercare dati prodotto, produttore, immagini e categoria tramite EAN/UPC/ISBN.",
            "badge": "manuale",
            "free": True,
            "fields": [
                field("provider.goupc.enabled", "Stato", "Mostra il link manuale Go-UPC tra i risultati lookup.", boolean=True),
                field("provider.goupc.url", "URL ricerca", "Template URL. Variabili disponibili: {barcode}, {ean}, {upc}, {gtin}."),
            ],
        },
        {
            "title": "Open Food Facts",
            "kind": "Alimentare",
            "description": "Provider libero specifico per prodotti alimentari. Rimane separato dai provider tecnologici, ma può essere utile in magazzini misti.",
            "badge": "free · no key",
            "free": True,
            "fields": [field("provider.openfoodfacts.enabled", "Stato", "Abilita o disabilita Open Food Facts.", boolean=True)],
        },
        {
            "title": "DuckDuckGo Instant Answer",
            "kind": "Ricerca web senza chiave",
            "description": "Provider basato sulla DuckDuckGo Instant Answer API. Non richiede API key e non effettua scraping; può creare un articolo quando l'API restituisce un risultato strutturato utile, altrimenti fornisce un link di ricerca manuale.",
            "badge": "free · no key · no scraping",
            "free": True,
            "fields": [
                field("provider.duckduckgo.enabled", "Stato", "Abilita o disabilita il lookup DuckDuckGo Instant Answer.", boolean=True),
                field("provider.duckduckgo.query_template", "Template query", "Template della query. Variabili disponibili: {raw}, {value}, {type}."),
            ],
        },
        {
            "title": "Google Web Search",
            "kind": "Ricerca Google senza CSE",
            "description": "Plugin opzionale che non usa Custom Search Engine e non richiede cx/API key. Genera link di verifica manuale e, se abilitato, prova a rilevare EAN/GTIN dai risultati disponibili e da alcune pagine candidate, usando poi i provider barcode configurati.",
            "badge": "no CSE · no key · EAN assistito",
            "free": True,
            "fields": [
                field("provider.google_web.enabled", "Stato", "Abilita o disabilita il link di ricerca Google senza Custom Search Engine.", boolean=True),
                field("provider.google_web.query_template", "Template query", "Template della query. Variabili disponibili: {raw}, {value}, {type}. Può essere usato anche con il solo nome articolo."),
                field("provider.google_web.base_url", "URL ricerca", "Template URL. Default: https://www.google.com/search?q={query}."),
                field("provider.google_web.extract_ean_enabled", "Estrazione EAN/GTIN", "Prova a individuare codici EAN/GTIN dai risultati Google e dalle pagine candidate quando si cerca per nome articolo.", boolean=True),
                field("provider.google_web.max_result_pages", "Pagine candidate", "Numero massimo di pagine risultato da aprire per cercare EAN/GTIN. Valore consigliato: 3."),
            ],
        },
        {
            "title": "Plugin import",
            "kind": "Import dati",
            "description": "Abilita o disabilita le facility di importazione. Quando InvenTree è attivo, compare una voce di menu dedicata per gli amministratori.",
            "badge": "plugin",
            "free": True,
            "fields": [
                field("plugin.import.inventree.enabled", "Import InvenTree", "Mostra la voce Admin dedicata e abilita l'import tramite REST API InvenTree.", boolean=True),
                field("plugin.import.csv.enabled", "Import CSV", "Abilita il plugin di import CSV compatibile con esportazioni InvenTree.", boolean=True),
            ],
        },
        {
            "title": "Barcode Lookup",
            "kind": "Opzionale con chiave",
            "description": "Provider Barcode Lookup API già supportato. Usarlo solo se si dispone di una chiave valida.",
            "badge": "richiede chiave",
            "free": False,
            "fields": [
                field("provider.barcodelookup.enabled", "Stato", "Abilita o disabilita Barcode Lookup API.", boolean=True),
                field("provider.barcodelookup.api_key", "API key", "Chiave Barcode Lookup API.", secret=True),
            ],
        },
    ]


@bp.route("/admin/articles", methods=["GET", "POST"])
@login_required
@require_admin
def admin_articles_config():
    keys = ["articles.delete_zero_quantity_batches"]
    if request.method == "POST":
        set_config("articles.delete_zero_quantity_batches", "1" if request.form.get("articles.delete_zero_quantity_batches") == "1" else "0")
        _audit("config_update", "articles")
        flash("Configurazione articoli salvata.", "ok")
        return redirect(url_for("store_organizer.admin_articles_config"))
    values = {row["key"]: row["value"] for row in list_config("articles") if row["key"] in keys}
    return render_template("admin_articles.html", values=values)


@bp.get("/admin/database")
@login_required
@require_admin
def admin_database():
    return render_template("admin_database.html", configs=list_config("database"), migrations=list_migrations())


@bp.get("/admin/audit")
@login_required
@require_admin
def admin_audit():
    from .operations import audit_view
    return audit_view()


@bp.route("/admin/users", methods=["GET", "POST"])
@login_required
@require_admin
def admin_users():
    if request.method == "POST":
        upsert_user(
            username=request.form.get("username", "").strip(),
            display_name=request.form.get("display_name", "").strip(),
            email=request.form.get("email", "").strip(),
            auth_type=request.form.get("auth_type", "local"),
            password=request.form.get("password", ""),
            external_id=request.form.get("external_id", "").strip(),
            role=request.form.get("role", "reader"),
            is_active=request.form.get("is_active") == "1",
        )
        _audit("user_upsert", request.form.get("username", ""))
        flash("Utente salvato.", "ok")
        return redirect(url_for("store_organizer.admin_users"))
    return render_template("admin_users.html", users=list_users())


@bp.post("/api/reload")
@login_required
@require_writer
def reload_catalog():
    catalog.reload()
    _seed_local_catalog()
    return jsonify({"status": "ok", "items": len(list_articles())})


@bp.get("/api/articles")
@login_required
def api_list_articles():
    query = request.args.get("q", "").strip()
    min_qty_raw = request.args.get("min_qty", "").strip()
    min_quantity = int(min_qty_raw) if min_qty_raw.isdigit() else None
    items = list_articles(query, min_quantity=min_quantity)
    if not current_user.can_write:
        for article in items:
            for batch in article["batches"]:
                batch["documents"] = []
    return jsonify({"items": items})


@bp.get("/articles/<path:barcode>")
@login_required
def article_detail(barcode: str):
    article = db_get_article(db.resolve_article_code(barcode))
    if not article:
        flash("Articolo non trovato.", "error")
        return redirect(url_for("store_organizer.index"))
    return render_template("article_detail.html", article=article, stock_revision=_stock_revision(article))


_PRODUCER_LOGO_ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".svg", ".webp", ".gif"}
_PRODUCER_LOGO_ALLOWED_TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/jpg": ".jpg", "image/svg+xml": ".svg", "image/webp": ".webp", "image/gif": ".gif"}
_PRODUCER_LOGO_MAX_BYTES = 5 * 1024 * 1024
_SVG_FORBIDDEN_TAGS = {"script", "foreignobject", "iframe", "object", "embed", "audio", "video", "canvas"}
_SVG_URL_ATTRS = {"href", "{http://www.w3.org/1999/xlink}href", "src"}


def _producer_logo_upload_dir() -> Path:
    directory = project_path(os.getenv("SO_UPLOAD_DIR", "uploads")) / "producer_logos"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _producer_logo_public_url(filename: str) -> str:
    return url_for("store_organizer.producer_logo_file", filename=filename)


def _delete_local_producer_logo_url(logo_url: str) -> None:
    prefix = url_for("store_organizer.producer_logo_file", filename="")
    logo_url = (logo_url or "").strip()
    if not logo_url.startswith(prefix):
        return
    filename = logo_url[len(prefix):].split("?", 1)[0].split("#", 1)[0]
    safe = secure_filename(filename)
    if not safe or safe != filename:
        return
    path = _producer_logo_upload_dir() / safe
    try:
        if path.exists() and path.is_file():
            path.unlink()
    except OSError:
        pass


def _xml_local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _sanitize_svg_logo(data: bytes) -> bytes:
    if b"<!ENTITY" in data[:4096].upper() or b"<!DOCTYPE" in data[:4096].upper():
        raise ValueError("SVG con doctype o entity non ammesso")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise ValueError("SVG non valido") from exc
    if _xml_local_name(root.tag) != "svg":
        raise ValueError("Il file SVG deve avere un elemento radice svg")
    for element in list(root.iter()):
        if _xml_local_name(element.tag) in _SVG_FORBIDDEN_TAGS:
            raise ValueError("SVG con contenuto attivo non ammesso")
        for attr in list(element.attrib):
            attr_name = attr.lower()
            attr_value = (element.attrib.get(attr) or "").strip().lower()
            if attr_name.startswith("on"):
                del element.attrib[attr]
                continue
            if attr_name in _SVG_URL_ATTRS and not (attr_value.startswith("data:image/") or attr_value.startswith("#")):
                del element.attrib[attr]
                continue
            if "javascript:" in attr_value:
                raise ValueError("SVG con URL javascript non ammesso")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def _store_producer_logo_bytes(data: bytes, producer_name: str, ext: str) -> str:
    ext = (ext or "").lower()
    if ext == ".jpeg":
        ext = ".jpg"
    if ext not in _PRODUCER_LOGO_ALLOWED_EXTENSIONS:
        raise ValueError("Formato logo non ammesso")
    if not data or len(data) > _PRODUCER_LOGO_MAX_BYTES:
        raise ValueError("Logo produttore vuoto o troppo grande")
    if ext == ".svg":
        data = _sanitize_svg_logo(data)
    slug = secure_filename(producer_name or "producer") or "producer"
    filename = f"{slug}-{uuid.uuid4().hex[:12]}{ext}"
    path = _producer_logo_upload_dir() / filename
    path.write_bytes(data)
    return _producer_logo_public_url(filename)


def _save_producer_logo_file(file_storage, producer_name: str) -> str:
    if not file_storage or not file_storage.filename:
        return ""
    filename = secure_filename(file_storage.filename)
    ext = Path(filename).suffix.lower()
    return _store_producer_logo_bytes(file_storage.read(), producer_name, ext)


def _localize_producer_logo(logo_url: str, producer_name: str) -> str:
    logo_url = (logo_url or "").strip()
    if not logo_url:
        return ""
    if logo_url.startswith(url_for("store_organizer.producer_logo_file", filename="")):
        return logo_url
    parsed = urlparse(logo_url)
    if parsed.scheme not in {"http", "https"}:
        return logo_url
    response = requests.get(logo_url, timeout=10, headers={"User-Agent": "StoreOrganizer/0.1"})
    response.raise_for_status()
    content_type = (response.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
    ext = _PRODUCER_LOGO_ALLOWED_TYPES.get(content_type)
    if not ext:
        ext = Path(parsed.path).suffix.lower()
    return _store_producer_logo_bytes(response.content, producer_name, ext)


@bp.get("/uploads/producer-logos/<path:filename>")
@login_required
def producer_logo_file(filename: str):
    safe = secure_filename(filename)
    if safe != filename:
        abort(404)
    response = send_from_directory(_producer_logo_upload_dir(), safe, as_attachment=False)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    if safe.lower().endswith(".svg"):
        response.headers["Content-Security-Policy"] = "default-src 'none'; img-src data:; style-src 'unsafe-inline'; sandbox"
    return response


def _article_image_upload_dir() -> Path:
    directory = project_path(os.getenv("SO_UPLOAD_DIR", "uploads")) / "article_images"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _article_image_public_url(filename: str) -> str:
    return url_for("store_organizer.article_image_file", filename=filename)


def _store_article_image_bytes(data: bytes, article_name: str, ext: str) -> str:
    ext = (ext or "").lower()
    if ext == ".jpeg":
        ext = ".jpg"
    if ext not in _PRODUCER_LOGO_ALLOWED_EXTENSIONS:
        raise ValueError("Formato immagine articolo non ammesso")
    if not data or len(data) > _PRODUCER_LOGO_MAX_BYTES:
        raise ValueError("Immagine articolo vuota o troppo grande")
    if ext == ".svg":
        data = _sanitize_svg_logo(data)
    slug = secure_filename(article_name or "article") or "article"
    filename = f"{slug}-{uuid.uuid4().hex[:12]}{ext}"
    path = _article_image_upload_dir() / filename
    path.write_bytes(data)
    return _article_image_public_url(filename)


def _save_article_image_file(file_storage, article_name: str) -> str:
    if not file_storage or not file_storage.filename:
        return ""
    filename = secure_filename(file_storage.filename)
    ext = Path(filename).suffix.lower()
    return _store_article_image_bytes(file_storage.read(), article_name, ext)


def _localize_article_image(image_url: str, article_name: str) -> str:
    image_url = (image_url or "").strip()
    if not image_url:
        return ""
    if image_url.startswith(url_for("store_organizer.article_image_file", filename="")):
        return image_url
    parsed = urlparse(image_url)
    if parsed.scheme not in {"http", "https"}:
        return image_url
    response = requests.get(image_url, timeout=10, headers={"User-Agent": os.getenv("SO_USER_AGENT", "StoreOrganizer/1.0")})
    response.raise_for_status()
    content_type = (response.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
    ext = _PRODUCER_LOGO_ALLOWED_TYPES.get(content_type)
    if not ext:
        ext = Path(parsed.path).suffix.lower()
    return _store_article_image_bytes(response.content, article_name, ext)


def _localize_article_image_for_article(article: Article) -> Article:
    if article.image_url:
        try:
            article.image_url = _localize_article_image(article.image_url, article.name or article.barcode)
        except Exception as exc:
            current_app.logger.warning("Article image could not be copied locally for %s: %s", article.barcode, exc)
    return article


@bp.get("/uploads/article-images/<path:filename>")
@login_required
def article_image_file(filename: str):
    safe = secure_filename(filename)
    if safe != filename:
        abort(404)
    response = send_from_directory(_article_image_upload_dir(), safe, as_attachment=False)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    if safe.lower().endswith(".svg"):
        response.headers["Content-Security-Policy"] = "default-src 'none'; img-src data:; style-src 'unsafe-inline'; sandbox"
    return response


@bp.route("/operators/producers", methods=["GET", "POST"])
@login_required
def producers_page():
    if request.method == "POST":
        if not getattr(current_user, "can_write", False):
            abort(403)
        name = request.form.get("name", "").strip()
        if not name:
            flash("Nome produttore obbligatorio.", "error")
        else:
            logo_url = request.form.get("logo_url", "").strip()
            logo_file = request.files.get("logo_file")
            try:
                if logo_file and logo_file.filename:
                    logo_url = _save_producer_logo_file(logo_file, name)
                else:
                    logo_url = _localize_producer_logo(logo_url, name)
            except Exception as exc:
                flash(f"Logo produttore non copiato localmente: {exc}", "error")
                return redirect(url_for("store_organizer.producers_page"))
            upsert_brand(
                name,
                website_url=request.form.get("website_url", "").strip(),
                logo_url=logo_url,
                source_url=request.form.get("source_url", "").strip(),
                raw_payload={"source": "producer_management"},
            )
            _audit("producer_upsert", name)
            flash("Produttore salvato.", "ok")
        return redirect(url_for("store_organizer.producers_page"))
    return render_template("producers.html", producers=list_brands())


@bp.post("/operators/producers/<path:name>/delete")
@login_required
@require_writer
def delete_producer(name: str):
    ok, message = delete_brand(name)
    flash(message, "ok" if ok else "error")
    _audit("producer_delete", name, "ok" if ok else "blocked")
    return redirect(url_for("store_organizer.producers_page"))


@bp.get("/brands/<path:brand>")
@login_required
def brand_detail(brand: str):
    summary = get_brand_summary(brand)
    if not summary:
        flash("Produttore non trovato.", "error")
        return redirect(url_for("store_organizer.index"))
    return render_template("brand_detail.html", brand=summary)


@bp.post("/brands/<path:brand>/update")
@login_required
@require_writer
def update_brand_route(brand: str):
    name = brand.strip()
    website_url = request.form.get("website_url", "").strip()
    logo_url = request.form.get("logo_url", "").strip()
    source_url = request.form.get("source_url", "").strip() or website_url
    clear_logo = request.form.get("clear_logo") == "1"
    logo_file = request.files.get("logo_file")
    old_logo = (get_brand_summary(name) or {}).get("image_url", "")
    try:
        if clear_logo:
            logo_url = ""
        elif logo_file and logo_file.filename:
            logo_url = _save_producer_logo_file(logo_file, name)
        else:
            logo_url = _localize_producer_logo(logo_url, name)
    except Exception as exc:
        flash(f"Logo produttore non copiato localmente: {exc}", "error")
        return redirect(url_for("store_organizer.brand_detail", brand=name))
    if old_logo and (clear_logo or (logo_url and logo_url != old_logo)):
        _delete_local_producer_logo_url(old_logo)
    updated = update_brand_metadata(name, website_url=website_url, logo_url=logo_url, source_url=source_url, clear_logo=clear_logo)
    if not updated:
        flash("Produttore non trovato o nome non valido.", "error")
        return redirect(url_for("store_organizer.index"))
    _audit("brand_update", name, website_url)
    flash("URL e logo del produttore aggiornati.", "ok")
    return redirect(url_for("store_organizer.brand_detail", brand=name))


@bp.post("/brands/<path:brand>/logo/delete")
@login_required
@require_writer
def delete_brand_logo_route(brand: str):
    name = brand.strip()
    old_logo = (get_brand_summary(name) or {}).get("image_url", "")
    _delete_local_producer_logo_url(old_logo)
    updated = update_brand_metadata(name, clear_logo=True)
    if not updated:
        flash("Produttore non trovato o nome non valido.", "error")
        return redirect(url_for("store_organizer.index"))
    _audit("brand_logo_delete", name)
    flash("Logo del produttore eliminato.", "ok")
    return redirect(url_for("store_organizer.brand_detail", brand=name))


@bp.post("/brands/<path:brand>/refresh")
@login_required
@require_writer
def refresh_brand(brand: str):
    name = brand.strip()
    candidates = _google_brand_candidates(name) if _is_plugin_enabled("google_web_search", "lookup") else []
    if not candidates:
        flash("Nessun dato produttore aggiornabile trovato via ricerca web.", "error")
        return redirect(url_for("store_organizer.brand_detail", brand=name))
    selected = candidates[0]
    website_url = selected.get("url", "")
    logo_url = selected.get("logo_url", "") or _extract_logo_from_url(website_url)
    old_logo = (get_brand_summary(name) or {}).get("image_url", "")
    if logo_url:
        try:
            logo_url = _localize_producer_logo(logo_url, name)
        except Exception as exc:
            flash(f"Logo produttore non copiato localmente: {exc}", "error")
            return redirect(url_for("store_organizer.brand_detail", brand=name))
    if old_logo and logo_url and logo_url != old_logo:
        _delete_local_producer_logo_url(old_logo)
    upsert_brand(name, website_url=website_url, logo_url=logo_url, source_url=website_url, raw_payload={"updated_from": "google_web_search", "candidate": selected})
    _audit("brand_refresh", name, website_url)
    flash("Dati produttore aggiornati dalla ricerca web.", "ok")
    return redirect(url_for("store_organizer.brand_detail", brand=name))


@bp.post("/articles/<path:barcode>/update")
@login_required
@require_writer
def update_article_details_route(barcode: str):
    image_url = request.form.get("image_url", "").strip()
    upload = request.files.get("image_file")
    if upload and upload.filename:
        if not db_get_article(barcode):
            abort(404)
        try:
            image_url = _store_article_image_bytes(labels.product_image(upload), barcode, ".jpg")
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("store_organizer.article_detail", barcode=barcode))
    elif image_url:
        try:
            image_url = _localize_article_image(image_url, request.form.get("name", "").strip() or barcode)
        except Exception as exc:
            current_app.logger.warning("Article image could not be copied locally while updating %s: %s", barcode, exc)
    article = update_article_details(
        barcode,
        request.form.get("name", "").strip(),
        request.form.get("description", "").strip(),
        image_url,
    )
    if not article:
        flash("Articolo non trovato.", "error")
        return redirect(url_for("store_organizer.index"))
    _audit("article_update", barcode, "name_description_image")
    flash("Dati articolo aggiornati.", "ok")
    return redirect(url_for("store_organizer.article_detail", barcode=barcode))


def _quantity(value):
    raw = str(value).strip()
    if not re.fullmatch(r"[0-9]{1,10}", raw) or int(raw) > 2147483647:
        abort(400, description="La quantità deve essere un intero non negativo.")
    return int(raw)


@bp.post("/articles/<path:barcode>/batches")
@login_required
@require_writer
def create_batch(barcode: str):
    quantity = _quantity(request.form.get("quantity"))
    batch = create_article_batch(
        barcode,
        quantity,
        request.form.get("batch_date", "").strip(),
        request.form.get("serial_numbers", "").strip(),
        request.form.get("notes", "").strip(),
        request.form.get("batch_code", "").strip(),
        request.form.get("purchase_unit_price", "").strip(),
        location=request.form.get("location", "").strip(),
        purchase_currency=_purchase_currency(request.form),
    )
    if not batch:
        flash("Impossibile creare il batch: articolo non trovato.", "error")
    else:
        _audit("batch_create", str(batch["id"]), barcode)
        flash("Batch aggiunto correttamente.", "ok")
    return redirect(url_for("store_organizer.article_detail", barcode=barcode))


@bp.post("/batches/<int:batch_id>/update")
@login_required
@require_writer
def update_batch(batch_id: int):
    existing = get_article_batch(batch_id)
    if not existing:
        abort(404)
    batch = update_article_batch(
        batch_id,
        _quantity(request.form.get("quantity", existing.get("quantity") or 0)),
        request.form.get("batch_date", existing.get("batch_date") or ""),
        request.form.get("serial_numbers", existing.get("serial_numbers") or ""),
        request.form.get("notes", existing.get("notes") or ""),
        delete_if_zero=get_config("articles.delete_zero_quantity_batches", "0") == "1",
        location=request.form.get("location"),
        purchase_currency=_purchase_currency(request.form) if "purchase_currency" in request.form else None,
        batch_code=request.form.get("batch_code", existing.get("batch_code") or ""),
        purchase_unit_price=request.form.get("purchase_unit_price", existing.get("purchase_unit_price") or ""),
    )
    _audit("batch_update", str(batch_id), "deleted" if batch and batch.get("deleted") else "updated")
    flash("Batch eliminato perché la quantità è 0." if batch and batch.get("deleted") else "Batch aggiornato.", "ok")
    target_barcode = (batch or existing).get("article_barcode")
    return redirect(request.form.get("return_to") or url_for("store_organizer.article_detail", barcode=target_barcode))


@bp.post("/batches/<int:batch_id>/delete")
@login_required
@require_writer
def delete_batch_route(batch_id: int):
    existing = get_article_batch(batch_id)
    if not existing:
        flash("Batch non trovato.", "error")
        return redirect(request.form.get("return_to") or url_for("store_organizer.index"))
    deleted = delete_article_batch(batch_id)
    _audit("batch_delete", str(batch_id), existing.get("article_barcode", ""))
    flash("Batch eliminato." if deleted else "Batch non eliminato.", "ok" if deleted else "error")
    return redirect((request.form.get("return_to") or url_for("store_organizer.article_detail", barcode=existing["article_barcode"])) + "#inventory-list")


@bp.post("/batches/<int:batch_id>/quantity")
@login_required
@require_writer
def update_batch_quantity(batch_id: int):
    existing = get_article_batch(batch_id)
    if not existing:
        abort(404)
    batch = update_article_batch(
        batch_id,
        _quantity(request.form.get("quantity", existing.get("quantity") or 0)),
        existing.get("batch_date") or "",
        existing.get("serial_numbers") or "",
        existing.get("notes") or "",
        delete_if_zero=get_config("articles.delete_zero_quantity_batches", "0") == "1",
    )
    _audit("batch_quantity_update", str(batch_id), "deleted" if batch and batch.get("deleted") else str(request.form.get("quantity", "")))
    flash("Batch eliminato perché la quantità è 0." if batch and batch.get("deleted") else "Quantità batch aggiornata.", "ok")
    return redirect((request.form.get("return_to") or request.referrer or url_for("store_organizer.index")) + "#inventory-list")


@bp.post("/api/batches/<int:batch_id>")
@login_required
@require_writer
def api_update_batch(batch_id: int):
    existing = get_article_batch(batch_id)
    if not existing:
        return jsonify({"status": "error", "error": "Batch non trovato."}), 404
    payload = request.get_json(silent=True) or request.form
    batch = update_article_batch(
        batch_id,
        _quantity(payload.get("quantity", existing.get("quantity") or 0)),
        payload.get("batch_date", existing.get("batch_date") or ""),
        payload.get("serial_numbers", existing.get("serial_numbers") or ""),
        payload.get("notes", existing.get("notes") or ""),
        delete_if_zero=get_config("articles.delete_zero_quantity_batches", "0") == "1",
        location=payload.get("location"),
        batch_code=payload.get("batch_code") if "batch_code" in payload else None,
        purchase_unit_price=payload.get("purchase_unit_price") if "purchase_unit_price" in payload else None,
    )
    article = db_get_article(existing["article_barcode"])
    _audit("batch_api_update",str(batch_id),"deleted" if batch and batch.get("deleted") else "updated")
    return jsonify({"status": "ok", "batch": batch, "article": article, "deleted": bool(batch and batch.get("deleted"))})


@bp.get("/batches/<int:batch_id>")
@login_required
def batch_detail(batch_id: int):
    batch = get_article_batch(batch_id)
    if not batch:
        flash("Batch non trovato.", "error")
        return redirect(url_for("store_organizer.index"))
    return render_template("batch_detail.html", batch=batch)


@bp.post("/batches/<int:batch_id>/documents")
@login_required
@require_writer
def upload_batch_document(batch_id: int):
    batch = get_article_batch(batch_id)
    if not batch:
        abort(404)
    file = request.files.get("document")
    if not file or not file.filename:
        flash("Seleziona un documento PDF o JPG.", "error")
        return redirect(url_for("store_organizer.batch_detail", batch_id=batch_id))
    filename = secure_filename(file.filename)
    ext = os.path.splitext(filename)[1].lower()
    kind = request.form.get("kind", "Altro")
    until = request.form.get("retain_until","")
    if kind not in maintenance.KINDS or (until and (not current_user.is_admin or not maintenance.valid_expiry(until))):
        abort(400)
    types = {".pdf": (b"%PDF-", "application/pdf"), ".jpg": (b"\xff\xd8\xff", "image/jpeg"),
             ".jpeg": (b"\xff\xd8\xff", "image/jpeg"), ".png": (b"\x89PNG\r\n\x1a\n", "image/png")}
    head = file.stream.read(8)
    file.stream.seek(0)
    if ext not in types or not head.startswith(types[ext][0]):
        flash("Seleziona un PDF, JPG o PNG valido.", "error")
        return redirect(url_for("store_organizer.batch_detail", batch_id=batch_id))
    upload_dir = project_path(os.getenv("SO_UPLOAD_DIR", "uploads")) / "batches" / str(batch_id)
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored = f"{uuid.uuid4().hex}{ext}"
    path = upload_dir / stored
    try:
        file.save(path)
        doc = add_batch_document(batch_id, filename[:240], stored, types[ext][1], path.stat().st_size, kind, until)
        if not doc:
            abort(409)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    _audit("batch_document_upload", str(doc["id"]), f"lotto={batch_id}")
    flash("Documento caricato correttamente.", "ok")
    return redirect(url_for("store_organizer.batch_detail", batch_id=batch_id))


@bp.get("/batches/<int:batch_id>/documents/<int:document_id>")
@login_required
@require_writer
def batch_document(batch_id: int, document_id: int):
    doc = get_batch_document(document_id)
    if not doc or int(doc["batch_id"]) != int(batch_id):
        abort(404)
    directory = project_path(os.getenv("SO_UPLOAD_DIR", "uploads")) / "batches" / str(batch_id)
    response = send_from_directory(directory, doc["stored_filename"], mimetype=doc.get("content_type") or None,
                                   as_attachment=True, download_name=doc.get("original_filename"))
    response.headers["Cache-Control"] = "private, no-store"
    _audit("document_download", str(document_id))
    return response


@bp.get("/batches/<int:batch_id>/qr.svg")
@login_required
def batch_qr(batch_id: int):
    batch = get_article_batch(batch_id)
    if not batch:
        abort(404)
    import qrcode
    import qrcode.image.svg
    factory = qrcode.image.svg.SvgPathImage
    img = qrcode.make(f"STORE-ORGANIZER-BATCH:{batch_id}", image_factory=factory)
    return Response(img.to_string().decode("utf-8"), mimetype="image/svg+xml")



@bp.get("/api/google/search-url")
@login_required
def google_search_url():
    query = (request.args.get("q") or request.args.get("name") or "").strip()
    if not query:
        return jsonify({"status": "error", "error": "Nome articolo o query obbligatoria."}), 400
    if not _is_plugin_enabled("google_web_search", "lookup"):
        return jsonify({"status": "error", "error": "Plugin Google Web Search non abilitato."}), 403
    link = _google_search_link_for(query, "article_name")
    return jsonify({"status": "ok", **link})


@bp.get("/api/google/brand-search-url")
@login_required
def google_brand_search_url():
    brand = (request.args.get("q") or request.args.get("brand") or "").strip()
    if not brand:
        return jsonify({"status": "error", "error": "Nome produttore obbligatorio."}), 400
    if not _is_plugin_enabled("google_web_search", "lookup"):
        return jsonify({"status": "error", "error": "Plugin Google Web Search non abilitato."}), 403
    link = _google_search_link_for(f"{brand} brand logo", "brand_name")
    return jsonify({"status": "ok", **link})


@bp.get("/api/brands/assist")
@login_required
def api_brand_assist():
    brand = (request.args.get("q") or request.args.get("brand") or "").strip()
    if not brand:
        return jsonify({"status": "error", "error": "Nome produttore obbligatorio."}), 400
    existing = get_brand(brand)
    link = _google_search_link_for(f"{brand} sito ufficiale logo", "brand_name") if _is_plugin_enabled("google_web_search", "lookup") else {"query": brand, "search_url": ""}
    candidates = _google_brand_candidates(brand) if _is_plugin_enabled("google_web_search", "lookup") else []
    return jsonify({"status": "ok", "brand": existing, "google": link, "candidates": candidates, "manual_required": not bool(candidates or existing)})


@bp.post("/api/brands/confirm")
@login_required
@require_writer
def api_brand_confirm():
    payload = request.get_json(silent=True) or request.form
    name = (payload.get("name") or "").strip()
    website_url = (payload.get("website_url") or payload.get("url") or "").strip()
    logo_url = (payload.get("logo_url") or "").strip()
    source_url = (payload.get("source_url") or website_url).strip()
    if not name:
        return jsonify({"status": "error", "error": "Nome produttore obbligatorio."}), 400
    if website_url and not logo_url:
        logo_url = _extract_logo_from_url(website_url)
    if logo_url:
        try:
            logo_url = _localize_producer_logo(logo_url, name)
        except Exception as exc:
            return jsonify({"status": "error", "error": f"Logo produttore non copiato localmente: {exc}"}), 400
    brand = upsert_brand(name, website_url=website_url, logo_url=logo_url, source_url=source_url, raw_payload={"confirmed_by": "user"})
    _audit("brand_confirm", name, website_url)
    return jsonify({"status": "ok", "brand": brand})


@bp.route("/api/google/name-lookup", methods=["GET", "POST"])
@login_required
def google_name_lookup():
    name = (request.args.get("q") or request.args.get("name") or "").strip()
    if not name:
        return jsonify({"status": "error", "error": "Nome articolo obbligatorio."}), 400
    search_links = plugin_manager.search_links(name)
    link = next((item for item in search_links if item.get("plugin") == "google_web_search"), _google_search_link_for(name, "article_name"))
    parsed = parse_code_payload(name)
    ean_candidates: list[dict] = []

    if parsed.get("type") == "barcode":
        ean_candidates.append({"code": parsed["value"], "source": "input", "url": ""})
    else:
        ean_candidates = _google_find_ean_candidates(name)

    lookup_attempts: list[dict] = []
    for candidate in ean_candidates:
        article, lookups, source = _lookup_and_persist_barcode(candidate["code"])
        lookup_attempts.extend(lookups)
        if article:
            return jsonify({
                "found": True,
                "source": source,
                "article": article,
                "lookups": lookup_attempts,
                "persisted": request.method == "POST" and source != "database locale",
                "parsed": {"type": "barcode", "value": candidate["code"], "raw": name},
                "google": link,
                "search_links": search_links,
                "ean_candidates": ean_candidates,
                "ean_used": candidate,
            })

    if ean_candidates:
        return jsonify({
            "found": False,
            "manual_required": bool(getattr(current_user, "can_write", False)),
            "error": "Sono stati rilevati possibili codici EAN/GTIN dai risultati Google o dalle pagine candidate, ma nessun provider ha trovato automaticamente l'articolo.",
            "parsed": parsed,
            "lookups": lookup_attempts,
            "google": link,
            "search_links": search_links,
            "ean_candidates": ean_candidates,
        })
    return jsonify({
        "found": False,
        "manual_required": bool(getattr(current_user, "can_write", False)),
        "error": "Nessun EAN/GTIN rilevato automaticamente nel nome, nei risultati Google disponibili o nelle pagine candidate. Inserisci manualmente i dati se necessario.",
        "parsed": parsed,
        "google": link,
        "search_links": search_links,
        "ean_candidates": [],
    })


@bp.route("/api/articles/<path:code>", methods=["GET", "POST"])
@login_required
def get_article(code: str):
    parsed = parse_code_payload(code)
    if parsed["type"] == "empty":
        return jsonify({"found": False, "error": "Codice vuoto o non valido"}), 400

    local_article = db_get_article(db.resolve_article_code(parsed["value"]))
    if local_article is not None:
        if not current_user.can_write:
            for batch in local_article["batches"]:
                batch["documents"] = []
        return jsonify({
            "found": True,
            "source": local_article.get("source") or "database locale",
            "article": local_article,
            "lookups": [{"found": True, "source": "database locale"}],
            "parsed": parsed,
        })

    if not getattr(current_user, "can_write", False):
        return jsonify({"found": False, "code": code, "error": "Ruolo Writer o Admin richiesto per recuperare e registrare nuovi articoli dal web", "parsed": parsed, "manual_required": False}), 403

    parsed, external_results = plugin_manager.lookup(code)
    first_match = next((result for result in external_results if result.found and result.article), None)
    if first_match is not None:
        if request.method != "POST":
            return jsonify(found=True, persisted=False, source=first_match.source, parsed=parsed,
                           article=first_match.article.__dict__, lookups=[r.to_dict() for r in external_results])
        article_to_save = _localize_article_image_for_article(first_match.article)
        upsert_article(article_to_save, source=first_match.source, raw_payload=first_match.raw_payload)
        _audit("lookup_save",article_to_save.barcode)
        saved = db_get_article(article_to_save.barcode) or article_to_save.__dict__
        return jsonify({
            "found": True,
            "source": first_match.source,
            "article": saved,
            "lookups": [result.to_dict() for result in external_results],
            "persisted": True,
            "parsed": parsed,
        })

    return jsonify({
        "found": False,
        "code": code,
        "lookups": [result.to_dict() for result in external_results],
        "parsed": parsed,
        "manual_required": bool(getattr(current_user, "can_write", False)),
        "error": "Nessun provider web ha trovato dati sufficienti. Compila manualmente il nuovo articolo.",
    }), 404


def _purchase_currency(payload):
    currency = (payload.get("purchase_currency") or "").strip().upper()
    if currency and not re.fullmatch("[A-Z]{3}",currency):
        abort(400, "Valuta non valida.")
    return currency


def _stock_revision(article):
    return inventree_inventory.fingerprint([article["barcode"], article["quantity"],
                                          [[r["id"], r["quantity"], r["batch_code"], r["location"]]
                                           for r in article["batches"]]])


@bp.post("/articles/<barcode>/stock")
@login_required
@require_writer
def edit_stock(barcode):
    with transaction():
        if not db._lock_stock(barcode):
            abort(404)
        article = db_get_article(barcode)
        if request.form.get("revision") != _stock_revision(article):
            flash("Giacenze cambiate nel frattempo. Ricontrolla i valori.", "error")
        else:
            batches = article["batches"]
            if len(batches) > 1:
                amounts = {b["id"]: _quantity(request.form.get(f"batch_{b['id']}")) for b in batches}
                if sum(amounts.values()) > 2147483647:
                    abort(400)
                for b in batches:
                    if amounts[b["id"]] != b["quantity"]:
                        db.execute("UPDATE article_batches SET quantity=:q,updated_at=CURRENT_TIMESTAMP WHERE id=:id",
                                   {"q": amounts[b["id"]], "id": b["id"]})
                db._sync_article_quantity_from_batches(barcode)
            else:
                update_article_quantity(barcode, _quantity(request.form.get("quantity")))
            _audit("article_stock", barcode, f"{article['quantity']} -> {db_get_article(barcode)['quantity']}")
            flash("Giacenza aggiornata.", "ok")
    return redirect(url_for("store_organizer.article_detail", barcode=barcode))


@bp.post("/api/articles/<barcode>/quantity")
@login_required
@require_writer
def set_quantity(barcode: str):
    payload = request.get_json(silent=True) or request.form
    quantity = _quantity(payload.get("quantity"))
    raw_quantity_date = payload.get("quantity_date") if hasattr(payload, "get") else None
    quantity_date = raw_quantity_date.strip() if isinstance(raw_quantity_date, str) else None
    try:
        saved = update_article_quantity(barcode, quantity, quantity_date)
    except ValueError as exc:
        return jsonify(error=str(exc)), 409
    if not saved:
        return jsonify(error="Articolo non trovato."), 404
    _audit("article_stock",barcode,str(saved["quantity"]))
    return jsonify(status="ok", barcode=barcode, quantity=saved["quantity"], quantity_date=saved["quantity_date"])


@bp.delete("/api/articles/<path:barcode>")
@login_required
@require_writer
def api_delete_article(barcode: str):
    confirmation = unquote(request.headers.get("X-Confirm-Delete", ""))
    try:
        with transaction():
            if confirmation != barcode:
                return jsonify(error="Conferma esplicita richiesta per eliminare l’articolo."), 409
            deleted = delete_article(barcode)
            if deleted:
                _audit("article_delete", barcode)
    except ValueError as exc:
        return jsonify(error=str(exc), deleted=False), 409
    return jsonify({"status": "ok" if deleted else "not_found", "deleted": deleted, "barcode": barcode}), (200 if deleted else 404)


@bp.post("/api/articles/<path:barcode>/categories")
@login_required
@require_writer
def api_assign_article_categories(barcode: str):
    payload = request.get_json(silent=True) or request.form
    raw_ids = payload.get("category_ids", []) if hasattr(payload, "get") else []
    if isinstance(raw_ids, str):
        raw_ids = [item for item in raw_ids.replace(";", ",").split(",") if item.strip()]
    try:
        assign_article_categories(barcode, raw_ids)
    except ValueError as exc:
        return jsonify({"status": "error", "error": str(exc)}), 400
    _audit("article_categories_update", barcode, ",".join(str(x) for x in raw_ids))
    article = db_get_article(barcode)
    return jsonify({"status": "ok", "article": article})


@bp.get("/api/categories")
@login_required
def api_list_categories():
    return jsonify({"items": list_categories()})


@bp.post("/api/categories")
@login_required
@require_writer
def api_upsert_category():
    payload = request.get_json(silent=True) or request.form
    name = (payload.get("name") or "").strip()
    if not name:
        return jsonify({"status": "error", "error": "Il nome categoria è obbligatorio."}), 400
    category_id_raw = payload.get("id") or None
    category_id = int(category_id_raw) if str(category_id_raw or "").strip().isdigit() else None
    parent_raw = (payload.get("parent_id") or "").strip() if hasattr(payload.get("parent_id"), "strip") else payload.get("parent_id")
    parent_id = int(parent_raw) if str(parent_raw or "").strip().isdigit() else None
    saved_id = upsert_category(name=name, description=(payload.get("description") or "").strip(), color=(payload.get("color") or "").strip(), category_id=category_id, parent_id=parent_id)
    _audit("category_upsert", str(saved_id or ""), name)
    return jsonify({"status": "ok", "category_id": saved_id})


@bp.delete("/api/categories/<int:category_id>")
@login_required
@require_writer
def api_delete_category(category_id: int):
    ok, message = delete_category(category_id)
    if ok:
        _audit("category_delete", str(category_id))
    return jsonify({"status": "ok" if ok else "error", "error": None if ok else message, "message": message}), (200 if ok else 409)


@bp.post("/api/articles/photo-preview")
@login_required
@require_writer
def preview_product_photo():
    from .product_photo import preview
    try:
        jpeg, isolated = preview(request.files.get("photo"), request.form.get("cut") != "0",
                                 request.form.get("enhance") != "0", request.form.get("x"), request.form.get("y"))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    return Response(jpeg, mimetype="image/jpeg", headers={
        "Cache-Control": "private, no-store", "X-Product-Isolated": str(int(isolated))})


@bp.post("/api/articles/recognize")
@login_required
@require_writer
def recognize_article():
    if request.form.get("vision") == "1" and request.form.get("vision_revision", "") != vision.config()["revision"]:
        return jsonify(error="Il provider è cambiato. Ricarica e verifica la destinazione prima di inviare le foto."), 409
    try:
        result = labels.recognize(request.files.getlist("photos"), use_vision=request.form.get("vision") == "1")
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    for option in result["candidates"].get("barcode", []):
        code = normalize_barcode(option["value"])
        option["normalized"] = code
        target = db.resolve_article_code(code)
        match = label_stock(target)
        if match:
            option.update(target=target, existing=match["name"], quantity=match["quantity"], last_batch=match["last_batch"])
    response = jsonify(result)
    response.cache_control.no_store = True
    return response


@bp.post("/api/articles/from-label/batch")
@login_required
@require_writer
def add_label_batch():
    data = request.form
    barcode = normalize_barcode(data.get("barcode", ""))
    quantity = _quantity(data.get("quantity"))
    serials = data.get("serial_numbers", "").strip()
    if not quantity or not barcode:
        return jsonify(error="Per caricare un lotto serve una quantità positiva."), 400
    with transaction():
        stock = label_stock(barcode, lock=True)
        if (not stock or stock["name"] != data.get("existing")
                or str(stock["quantity"]) != data.get("previous")
                or str(stock["last_batch"]) != data.get("last_batch")):
            return jsonify(error="Scheda o giacenza cambiata. Ripeti la lettura prima di caricare il lotto.",
                           barcode=barcode), 409
        if stock["quantity"] + quantity > 2147483647:
            return jsonify(error="La quantità totale supera il limite consentito."), 400
        if serials:
            submitted = [part.strip().casefold() for part in serials.splitlines() if part.strip()]
            rows = fetchall("SELECT serial_numbers FROM article_batches WHERE article_barcode=:barcode",
                            {"barcode": barcode})
            used = {part.strip().casefold() for row in rows
                    for part in (row["serial_numbers"] or "").splitlines() if part.strip()}
            if len(set(submitted)) != len(submitted) or used.intersection(submitted):
                return jsonify(error="Seriale già presente. Verifica i lotti dell’articolo.", barcode=barcode), 409
        batch = create_article_batch(barcode, quantity, data.get("quantity_date", ""), serials,
                                     batch_code=data.get("batch_code", "").strip())
        _audit("batch_label_create", str(batch["id"]), barcode)
    return jsonify(barcode=barcode, url=url_for("store_organizer.article_detail", barcode=barcode)), 201


@bp.post("/api/articles/from-label")
@login_required
@require_writer
def save_label_article():
    # The operator submits reviewed fields. No raw OCR or QR payload is persisted.
    data = request.form
    barcode = normalize_barcode(data.get("barcode", ""))
    name = data.get("name", "").strip()
    if not barcode or not name:
        return jsonify(error="Compila il codice e il nome articolo."), 400
    quantity = _quantity(data.get("quantity", 0))
    serials = data.get("serial_numbers", "").strip()
    lot = data.get("batch_code", "").strip()
    if not quantity and (lot or serials):
        return jsonify(error="Indica la quantità per salvare lotto e seriali."), 400
    description = data.get("description", "").strip()
    model = data.get("model", "").strip()
    raw_code = data.get("barcode", "").strip()
    lines = [description]
    if model:
        lines.append("Modello: " + model)
    if raw_code != barcode:
        lines.append("Codice etichetta: " + raw_code)
    with transaction():
        owner = db.resolve_article_code(barcode)
        if owner != barcode:
            return jsonify(error="Codice già associato a una scheda.", barcode=owner), 409
        inserted = fetchone("INSERT INTO articles (barcode, name) VALUES (:code, :name) "
                            "ON CONFLICT(barcode) DO NOTHING RETURNING barcode",
                            {"code": barcode, "name": name})
        if not inserted:
            return jsonify(error="Codice già presente. Apri la scheda per aggiungere un lotto.", barcode=barcode), 409
        image_url = ""
        file = request.files.get("image_file")
        if file and file.filename:
            try:
                jpeg = labels.product_image(file)
            except ValueError as exc:
                abort(400, description=str(exc))
            image_url = _store_article_image_bytes(jpeg, name, ".jpg")
        article = Article(barcode, name, brand=data.get("brand", "").strip(),
                          category=data.get("category", "").strip() or "Senza categoria",
                          description="\n".join(filter(None, lines)), image_url=image_url,
                          provenance="Etichetta verificata")
        upsert_article(article, source="Etichetta verificata")
        if quantity:
            create_article_batch(barcode, quantity, data.get("quantity_date", ""), serials, batch_code=lot)
        _audit("article_label_create", barcode)
    return jsonify(barcode=barcode, url=url_for("store_organizer.article_detail", barcode=barcode)), 201


@bp.post("/api/articles/manual")
@login_required
@require_writer
def api_create_manual_article():
    payload = request.get_json(silent=True) or request.form
    barcode = normalize_barcode((payload.get("barcode") or payload.get("sku") or "").strip())
    name = (payload.get("name") or "").strip()
    if not barcode or not name:
        return jsonify({"status": "error", "error": "Codice/SKU e nome articolo sono obbligatori."}), 400
    quantity = _quantity(payload.get("quantity", 0))
    image_url = (payload.get("image_url") or "").strip()
    image_file = request.files.get("image_file")
    try:
        if image_file and image_file.filename:
            image_url = _save_article_image_file(image_file, name)
        elif image_url:
            image_url = _localize_article_image(image_url, name)
    except Exception as exc:
        return jsonify({"status": "error", "error": f"Immagine articolo non copiata localmente: {exc}"}), 400
    article = Article(
        barcode=barcode,
        name=name,
        brand=(payload.get("brand") or "").strip(),
        category=(payload.get("category") or "Senza categoria").strip(),
        provenance=(payload.get("provenance") or "Inserimento manuale").strip(),
        price=(payload.get("price") or "").strip(),
        currency=(payload.get("currency") or "EUR").strip() or "EUR",
        description=(payload.get("description") or "").strip(),
        image_url=image_url,
        brand_image_url=(payload.get("brand_image_url") or "").strip(),
    )
    upsert_article(article, source="Inserimento manuale", raw_payload={"manual": True}, quantity=0)
    quantity_date = (payload.get("quantity_date") or "").strip()
    if article.brand:
        brand_url = (payload.get("brand_url") or payload.get("website_url") or "").strip()
        brand_logo = (payload.get("brand_image_url") or "").strip()
        if brand_url or brand_logo:
            if brand_logo:
                brand_logo = _localize_producer_logo(brand_logo, article.brand)
            upsert_brand(article.brand, website_url=brand_url, logo_url=brand_logo, source_url=brand_url, raw_payload={"source": "manual_article_form"})
    if quantity:
        create_article_batch(article.barcode, quantity, quantity_date, (payload.get("serial_numbers") or "").strip(), "Batch iniziale da inserimento manuale", (payload.get("batch_code") or "").strip(), (payload.get("purchase_unit_price") or "").strip())
    saved = db_get_article(article.barcode)
    _audit("article_manual_create", article.barcode, article.name)
    return jsonify({"status": "ok", "article": saved})


@bp.get("/admin/import/inventree")
@login_required
@require_admin
def import_inventree_page():
    if not _is_plugin_enabled("inventree", "import"):
        flash("Plugin InvenTree non abilitato. Un amministratore può abilitarlo da Admin → Provider lookup.", "error")
        return redirect(url_for("store_organizer.index"))
    return render_template("import_inventree.html")


@bp.post("/api/import/inventree")
@login_required
@require_admin
def import_inventree():
    payload = request.get_json(silent=True) or request.form
    base_url = (payload.get("base_url") or "").strip()
    token = (payload.get("token") or "").strip()
    if not base_url or not token:
        return jsonify({"status": "error", "error": "base_url e token sono obbligatori"}), 400
    scope = payload.get("scope", "catalog")
    full = scope == "full"
    mode = payload.get("mode", "fill" if full else "update")
    preview = str(payload.get("preview", "0")) == "1"
    if scope not in ("catalog", "full") or mode not in (("fill", "new", "update") if full else ("new", "update")):
        return jsonify(error="Modalità di importazione non valida."), 400
    if full and not preview and not payload.get("revision"):
        return jsonify(error="Conferma l’anteprima prima di importare le giacenze."), 409
    try:
        plan = plugin_manager.import_items("inventree", base_url=base_url, token=token, plan=True, full=full,
                                           stock=str(payload.get("stock", "1")) == "1",
                                           photos=str(payload.get("photos", "1")) == "1")
        if preview:
            with transaction(snapshot=True):
                _, summary = inventree_inventory.prepare(plan, mode)
            return jsonify(status="ok", preview=True, **summary)
        result = inventree_inventory.apply_inventory(plan, mode, token, payload.get("revision"),
                                                     _article_image_upload_dir(), _article_image_public_url, _audit)
        return jsonify(status="ok", **result)
    except inventree_inventory.Changed:
        return jsonify(error="Dati o giacenze cambiati. Genera una nuova anteprima."), 409
    except requests.RequestException:
        return jsonify(error="Connessione a InvenTree non riuscita."), 502
    except ValueError as exc:
        return jsonify({"status": "error", "error": str(exc)}), 400
    except OSError:
        return jsonify(error="Impossibile salvare le foto. Controlla spazio e permessi sul volume upload."), 500


@bp.post("/api/import/csv")
@login_required
@require_writer
def import_csv():
    if "file" in request.files:
        csv_text = request.files["file"].read().decode("utf-8-sig")
    else:
        csv_text = request.get_data(as_text=True)
    try:
        articles = plugin_manager.import_items("csv", csv_text=csv_text)
    except ValueError as exc:
        return jsonify({"status": "error", "error": str(exc)}), 400
    count = import_articles(articles, source="CSV/InvenTree")
    _audit("csv_import",str(count))
    return jsonify({"status": "ok", "imported": count})


@bp.route("/admin/plugins", methods=["GET","POST"])
@login_required
@require_admin
def admin_plugins():
    builtins = {p["name"]:p for p in plugin_manager.list_plugins()}
    op, key = request.form.get("op"),request.form.get("key","")
    if request.method == "POST":
        try:
            if op == "refresh":
                _,message = registry.catalog(refresh=True)
                flash(message, "ok")
                _audit("plugin_refresh")
            else:
                if op not in ("install","update","enable","disable","remove") or not key:
                    abort(400)
                if op=="remove" and request.form.get("confirm")!="1":
                    abort(400)
                item = body = None
                if key not in builtins and op in ("install","update"):
                    item = registry.catalog()[0].get(key)
                    if not item or not registry.compatible(item) or item["sha256"] != request.form.get("digest"):
                        abort(409)
                    body = registry.package(item)
                with transaction():
                    maintenance.lock()
                    if key in builtins:
                        missing = registry.removed()
                        if op=="remove":
                            missing.add(key)
                        elif op=="install":
                            missing.discard(key)
                        elif op=="update" or key in missing:
                            abort(400)
                        db.set_config("plugin.removed",json.dumps(sorted(missing)))
                        db.set_config(registry.enabled_key(builtins[key]), "1" if op=="enable" else "0")
                    else:
                        registry.change(key,op,item,body)
                    _audit("plugin_"+op,key,item["version"] if item else "")
                flash("Stato plugin aggiornato.", "ok")
        except (ValueError,OSError,TypeError,RecursionError):
            _audit("plugin_rejected")
            flash("Pacchetto non disponibile, incompatibile o non valido. Stato precedente conservato.","error")
        return redirect(url_for("store_organizer.admin_plugins"))
    catalog,status = registry.catalog()
    installed = registry.installed()
    for key,obj in installed.items():
        catalog.setdefault(key,obj["entry"])
    return render_template("admin_plugins.html", plugins=list(builtins.values()), installed=installed,
                           catalog=catalog,status=status,registry=registry,version=APP_VERSION)


def _read_doc(slug: str) -> tuple[str, str]:
    from pathlib import Path
    allowed = {"brochure":"docs/brochure.md", "user_guide": "docs/user_guide.md", "admin_guide": "docs/admin_guide.md", "agid_production_guide": "docs/agid_production_guide.md"}
    if slug not in allowed:
        raise FileNotFoundError(slug)
    project_root = Path(__file__).resolve().parents[1]
    path = project_root / allowed[slug]
    return path.stem, path.read_text(encoding="utf-8")


def _markdown_to_html(text: str, highlight: str = "") -> str:
    import html, re
    parts = []
    in_list = False
    for line in text.splitlines():
        raw = line.rstrip()
        if not raw:
            if in_list:
                parts.append("</ul>"); in_list = False
            continue
        if raw.startswith("# "):
            if in_list: parts.append("</ul>"); in_list = False
            parts.append(f"<h1>{html.escape(raw[2:])}</h1>")
        elif raw.startswith("## "):
            if in_list: parts.append("</ul>"); in_list = False
            parts.append(f"<h2>{html.escape(raw[3:])}</h2>")
        elif raw.startswith("- "):
            if not in_list:
                parts.append("<ul>"); in_list = True
            parts.append(f"<li>{html.escape(raw[2:])}</li>")
        else:
            if in_list: parts.append("</ul>"); in_list = False
            parts.append(f"<p>{html.escape(raw)}</p>")
    if in_list: parts.append("</ul>")
    body = "\n".join(parts)
    if highlight:
        body = re.sub(re.escape(highlight), lambda m: f"<mark>{m.group(0)}</mark>", body, flags=re.I)
    return body


@bp.get("/docs")
@login_required
def docs_index():
    query = request.args.get("q", "").strip()
    docs = []
    for slug, title in [("brochure","Brochure"), ("user_guide", "Documentazione utente"), ("admin_guide", "Documentazione amministrativa"), ("agid_production_guide", "Guida produzione AGID")]:
        _, text = _read_doc(slug)
        if not query or query.lower() in text.lower():
            docs.append({"slug": slug, "title": title, "matches": text.lower().count(query.lower()) if query else 0})
    return render_template("docs.html", docs=docs, query=query)


@bp.get("/docs/<slug>")
@login_required
def docs_view(slug: str):
    title, text = _read_doc(slug)
    query = request.args.get("q", "").strip()
    return render_template("doc_view.html", slug=slug, title=title, html_body=_markdown_to_html(text, query), query=query)


@bp.get("/docs/<slug>.pdf")
@login_required
def docs_pdf(slug: str):
    from pathlib import Path
    project_root = Path(__file__).resolve().parents[1]
    pdf_map = {"brochure":project_root / "docs/brochure.pdf", "user_guide": project_root / "docs/user_guide.pdf", "admin_guide": project_root / "docs/admin_guide.pdf", "agid_production_guide": project_root / "docs/agid_production_guide.pdf"}
    if slug not in pdf_map or not pdf_map[slug].exists():
        return jsonify({"error": "PDF non disponibile"}), 404
    return send_file(pdf_map[slug], as_attachment=False, mimetype="application/pdf")


@bp.get("/info")
@login_required
def app_info():
    return render_template("info.html", app_name=APP_NAME, version=APP_VERSION, creator=APP_CREATOR, build=APP_BUILD, license_name=APP_LICENSE)


@bp.get("/admin/backup")
@login_required
@require_admin
def admin_backup():
    try:
        backup = build_full_backup(strict=True)
    except (ValueError, OSError):
        _audit("backup_failure","download")
        return "Backup interrotto. Verifica spazio, foto e documenti sul volume.", 409
    _audit("backup_full", "application")
    filename = f"store-organizer-backup-{APP_VERSION}-{APP_BUILD}.zip"
    return send_file(backup, as_attachment=True, download_name=filename, mimetype="application/zip")
