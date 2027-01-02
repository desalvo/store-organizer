from __future__ import annotations

from functools import wraps
from dataclasses import replace
from .plugins.product_codes import CATALOGUES
from .plugins.marketplaces import SHOPS, DESCRIPTION
from .plugins.equipment import EQUIPMENT, SETTINGS, EquipmentPlugin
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
from itsdangerous import BadSignature, URLSafeSerializer
from . import bulk, market_api, market_scan, stock_codes, shared_products, amazon_share, company_web, profiles, locations, maintenance, labels, vision, inventree_inventory, db
from .database import fetchall, fetchone, transaction
from sqlalchemy.exc import SQLAlchemyError
from . import warehouse_catalog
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
    upsert_user,
)
from .paths import project_path
from .plugins import PluginManager, registry
from .metadata import APP_BUILD, APP_CREATOR, APP_LICENSE, APP_NAME, APP_VERSION
from .i18n import tr

bp = Blueprint("store_organizer", __name__)
catalog = Catalog()
plugin_manager = PluginManager()


def require_admin(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not admin_required():
            if request.path.startswith("/api/"):
                return jsonify(error=tr("Ruolo Admin richiesto.")), 403
            flash(tr("Accesso amministrativo richiesto."), "error")
            return redirect(url_for("store_organizer.overview"))
        return view(*args, **kwargs)
    return wrapped


def require_writer(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated or not getattr(current_user, "can_write", False):
            if request.path.startswith("/api/"):
                return jsonify(error=tr("Ruolo Writer o Admin richiesto.")), 403
            flash(tr("Ruolo Writer o Admin richiesto per modificare il magazzino."), "error")
            return redirect(url_for("store_organizer.overview"))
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
        "google_web_plugin_enabled": _web_enabled(),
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


def _reuse_lookup(code):
    if request.method != "POST" or not warehouse_catalog.decide(code):
        return None
    code = normalize_barcode(code)
    with transaction():
        warehouse_catalog.lock_code(code)
        if not db_get_article(code):
            upsert_article(Article(code,code), source="catalog", quantity=0)
            _audit("catalog_reuse", code)
        return db_get_article(code)


def _lookup_and_persist_barcode(barcode: str) -> tuple[dict | None, list[dict], str]:
    local_article = db_get_article(db.resolve_article_code(barcode))
    if local_article:
        return local_article, [{"found": True, "source": "database locale"}], "database locale"
    if not getattr(current_user, "can_write", False):
        return None, [], ""
    shared = _reuse_lookup(barcode)
    if shared:
        return shared, [], "catalog"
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
        return company_web.inspect_site(url).get("logo_url","")
    except company_web.ERRORS:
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
        seen = set()
        for url in _candidate_urls_from_google_html(response.text[:800000], limit=12):
            parsed = urlparse(url)
            if not profiles.web_link(url) or parsed.hostname in seen or "gstatic." in parsed.netloc:
                continue
            seen.add(parsed.hostname)
            candidates.append({"title": parsed.netloc.removeprefix("www."), "url": url, "logo_url": ""})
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
    if getattr(g, "warehouse_id", 0):
        details = f"[magazzino {g.warehouse_id}] {details}".rstrip()
    add_audit_log(actor, action, target, details)
    g.audited = True


@bp.errorhandler(stock_codes.Conflict)
def stock_error(exc):
    if request.path.startswith("/api/"):
        return jsonify(error=str(exc)), 409
    flash(str(exc), "error")
    args = request.view_args or {}
    if "batch_id" in args:
        return redirect(url_for(".batch_detail", batch_id=args["batch_id"]))
    return redirect(url_for(".article_detail", barcode=args["barcode"]))


def _choices(rows):
    for row in rows:
        row["url"] = url_for(".article_detail", barcode=row["barcode"])
    return jsonify(error=tr("Il codice corrisponde a più articoli. Scegli la scheda corretta."),
                   found=False, matches=rows), 409


def _initial_category(data):
    """Prefer a stable ID from the picker. Never guess which same-named leaf was intended."""
    db._lock_categories()
    name = (data.get("category") or "").strip()
    if data.get("category_id"):
        raw = str(data["category_id"])
        found = db.get_category(int(raw)) if re.fullmatch(r"[1-9][0-9]{0,8}", raw) else None
        if not found or (name and name not in (found["name"], found["path"])):
            raise stock_codes.Conflict(tr("La categoria è cambiata. Selezionala di nuovo."))
        return found
    if not name:
        return db.get_category(db.ensure_default_category())
    matches = [r for r in list_categories() if name.casefold() in
               (r["name"].casefold(), r["path"].casefold())]
    if len(matches) > 1:
        raise stock_codes.Conflict(tr("Più categorie hanno questo nome. Seleziona il percorso completo."))
    if matches:
        return matches[0]
    if " / " in name:
        raise stock_codes.Conflict(tr("Percorso non trovato. Seleziona una categoria o creala prima di salvare."))
    return db.get_category(db.ensure_category(name))


@bp.app_template_global("batch_revision")
def _batch_revision(batch):
    return inventree_inventory.fingerprint(db.batch_state(batch))


def _expected(batch, data):
    if "revision" in data and data["revision"] != _batch_revision(batch):
        raise stock_codes.Conflict(tr("Il lotto è cambiato. Ricontrolla quantità e seriali."))
    return db.batch_state(batch)


@bp.get("/")
@login_required
def overview():
    # Keep previously shared catalog URLs and query filters functional.
    if request.args.keys() & {"q","category","page","producer","manage","view","min_qty",
                              "category_page","article_page_size","category_page_size",
                              "category_page_size_mode","article_page_size_mode",
                              "category_page_size_custom","article_page_size_custom"}:
        return index()
    from .reports import overview_metrics
    with transaction(snapshot=True):
        metrics = overview_metrics()
    return render_template("overview.html", **metrics)


@bp.get("/articles")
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
    view = "list" if request.args.get("view", "list") == "list" else "grid"
    # Count distinct articles after filtering, before paginating either list.
    threshold = 5
    totals = dict(units=0, low=0, empty=0, available=0)
    for entry in articles:
        quantity = entry["quantity"] or 0
        totals["units"] += quantity
        totals["empty" if quantity == 0 else "low" if quantity <= threshold else "available"] += 1
    visible = articles[(page - 1) * page_size:page * page_size]
    for entry in visible:
        by_place = {}
        for batch in entry["batches"]:
            if batch["quantity"]:
                key = batch["location"] or "Senza ubicazione"
                by_place[key] = by_place.get(key, 0) + batch["quantity"]
        if not by_place and entry["quantity"]:
            by_place["Senza ubicazione"] = entry["quantity"]
        entry["stock_places"] = sorted(by_place.items(), key=lambda pair: -pair[1])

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
        articles=visible, totals=totals, threshold=threshold,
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
    return render_template("article_lookup.html", icecat_enabled=_is_plugin_enabled("icecat","lookup"), amazon_enabled=_is_plugin_enabled("amazon_it","lookup"), categories=list_categories(), vision_enabled=labels.vision_enabled(),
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
        return redirect(url_for("store_organizer.overview"))
    error = ""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = authenticate_local(username, password) or authenticate_ldap(username, password)
        if user:
            session.clear()
            session.permanent = True
            login_user(user)
            from .devices import enroll
            enroll(user)
            _audit("login_success", username)
            return redirect(url_for("store_organizer.overview"))
        _audit("login_failure", username)
        error = "Credenziali non valide o utente disabilitato."
    return render_template("login.html", error=error, sso_enabled=sso_enabled())


@bp.post("/logout")
@login_required
def logout():
    from .devices import forget
    forget()
    logout_user()
    session.clear()
    return redirect(url_for("store_organizer.login"))


@bp.get("/login/sso")
def sso_login():
    if not sso_enabled():
        flash(tr("SSO non configurato."), "error")
        return redirect(url_for("store_organizer.login"))
    response = sso_login_redirect()
    if response is None:
        flash(tr("Impossibile avviare SSO. Verifica le impostazioni del provider."), "error")
        return redirect(url_for("store_organizer.login"))
    return response


@bp.get("/auth/sso/callback")
def sso_callback():
    user = handle_sso_callback()
    if user:
        session.clear()
        session.permanent = True
        login_user(user)
        return redirect(url_for("store_organizer.overview"))
    flash(tr("Login SSO non riuscito."), "error")
    return redirect(url_for("store_organizer.login"))


@bp.get("/health")
def health():
    return jsonify({"status": "ok", "service": tr("Store Organizer")})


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
                flash(tr("Configurazione cambiata o servizio non pronto."), "error")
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
                    flash(tr("Prova riuscita. Letto SO457.") if found else tr("Risposta ricevuta, codice SO457 non riconosciuto."),
                          "success" if found else "error")
                    _audit("vision_test", cfg["provider"])
                except (requests.RequestException, KeyError, ValueError, TypeError, IndexError, AttributeError, RecursionError):
                    flash(tr("Prova fallita. Controlla modello, URL, credenziali e timeout."), "error")
        else:
            try:
                vision.configure(request.form)
            except ValueError as exc:
                flash(str(exc), "error")
            except OSError:
                flash(tr("Impossibile scrivere sul volume dati."), "error")
            else:
                from .plugins.workshop.store import put
                provider = vision.read("settings.json", {}).get("provider")
                if provider and provider != "off":
                    put("activation", "vision."+provider, True)
                if op in ("install", "start", "update"):
                    from .model_recovery import selected as selected_model
                    selected_model("vision")
                _audit("vision_" + op, cfg["provider"])
                flash(tr("Preferenze salvate. Controlla lo stato del motore."), "success")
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


@bp.route("/admin/mapper", methods=["GET", "POST"])
@login_required
@require_admin
def admin_mapper():
    from .plugins.workshop.spatial import configure_history, history_limit
    if request.method == "POST":
        if request.form.get("confirm") != "1":
            abort(400)
        try:
            configure_history(int(request.form.get("limit", "")), int(request.form.get("previous", "")))
        except ValueError:
            abort(400)
        flash(tr("Salvato."), "ok")
        return redirect(url_for("store_organizer.admin_mapper"))
    return render_template("admin_mapper.html", limit=history_limit())


@bp.route("/admin/auth", methods=["GET", "POST"])
@login_required
@require_admin
def admin_auth_config():
    groups = _auth_config_groups()
    if request.method == "POST":
        _save_fields(groups)
        _audit("config_update", "authentication")
        flash(tr("Configurazione autenticazione salvata."), "ok")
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
        flash(tr("Configurazione provider salvata."), "ok")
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

    def api_fields(key):
        if key not in market_api.FIELDS:
            return []
        result = [field(f"provider.{key}.pn_enabled", "Ricerca PN tramite API",
                        "Facoltativa. Richiede credenziali e può consumare la quota del servizio.", boolean=True)]
        if key != "amazon_sp":
            for param, label in market_api.FIELDS[key].items():
                result.append(field(f"provider.{key}.{param}", label, "Configura solo per il tuo account.", secret=True))
        return result

    additional = []
    for key, (title, description) in EQUIPMENT.items():
        fields = [field(f"provider.{key}.enabled","Stato","Attiva il plugin per le nuove ricerche.",boolean=True)]
        for param,label,secret in SETTINGS[key]:
            fields.append(field(f"provider.{key}.{param}",label,"Configura solo per il tuo account.",secret=secret))
        fields.extend(api_fields(key))
        free = key in ("amazon_it","icecat")
        additional.append(dict(title=title,kind="Tecnologia e marketplace",description=description,
                               badge="opzione gratuita" if free else "richiede credenziali",free=free,fields=fields))
    for key, shop in SHOPS.items():
        fields = [field(f"provider.{key}.enabled","Stato","Attiva il plugin per le nuove ricerche.",boolean=True)]
        fields.extend(api_fields(key))
        additional.append(dict(title=shop.name,kind="Tecnologia e marketplace",description=DESCRIPTION,
                               badge="opzione gratuita",free=True,fields=fields))
    for key, (title, description) in CATALOGUES.items():
        fields = [field(f"provider.{key}.enabled","Stato","Invia solo il GTIN verificato.",boolean=True)]
        if key=="goupc_api":
            fields.append(field("provider.goupc_api.api_key","API key","Chiave Go-UPC. Verifica prima la quota.",secret=True))
        additional.append(dict(title=title,kind="Barcode e QR con GTIN",description=description,
                               badge="richiede chiave" if key=="goupc_api" else "senza chiave",
                               free=key!="goupc_api",fields=fields))
    return [
        *additional,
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
        flash(tr("Configurazione articoli salvata."), "ok")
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
        flash(tr("Utente salvato."), "ok")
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
                batch.pop("purchase_url",None)
    return jsonify({"items": items})


@bp.get("/articles/<path:barcode>")
@login_required
def article_detail(barcode: str):
    article = db_get_article(db.resolve_article_code(barcode))
    if not article:
        flash(tr("Articolo non trovato."), "error")
        return redirect(url_for("store_organizer.index"))
    return render_template("article_detail.html", article=article, stock_revision=_stock_revision(article),
                           categories=list_categories() if current_user.can_write else [])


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


def _has_logo(url):
    return fetchone("""SELECT 1 FROM brands WHERE warehouse_id=:active_wh AND logo_url=:url
        UNION ALL SELECT 1 FROM articles WHERE warehouse_id=:active_wh AND brand_image_url=:url LIMIT 1""",
        dict(url=url))


def _has_photo(url):
    if fetchone("SELECT 1 FROM inventory_articles WHERE warehouse_id=:active_wh AND image_url=:url LIMIT 1",
                dict(url=url)):
        return True
    candidates = fetchall("""SELECT shared_data FROM articles
        WHERE warehouse_id=:active_wh AND shared_data LIKE :needle""", dict(needle="%"+url+"%"))
    return any(url in json.loads(row["shared_data"]).get("photos", []) for row in candidates)


def _delete_local_producer_logo_url(logo_url: str) -> None:
    prefix = url_for("store_organizer.producer_logo_file", filename="")
    logo_url = (logo_url or "").strip()
    if not logo_url.startswith(prefix):
        return
    filename = logo_url[len(prefix):].split("?", 1)[0].split("#", 1)[0]
    safe = secure_filename(filename)
    if not safe or safe != filename:
        return
    if fetchone("""SELECT 1 FROM brands WHERE logo_url=:url
                UNION ALL SELECT 1 FROM articles WHERE brand_image_url=:url LIMIT 1""", dict(url=logo_url)):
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
        raise ValueError(tr("SVG con doctype o entity non ammesso"))
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise ValueError(tr("SVG non valido")) from exc
    if _xml_local_name(root.tag) != "svg":
        raise ValueError(tr("Il file SVG deve avere un elemento radice svg"))
    for element in list(root.iter()):
        if _xml_local_name(element.tag) in _SVG_FORBIDDEN_TAGS:
            raise ValueError(tr("SVG con contenuto attivo non ammesso"))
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
                raise ValueError(tr("SVG con URL javascript non ammesso"))
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def _store_producer_logo_bytes(data: bytes, producer_name: str, ext: str) -> str:
    ext = (ext or "").lower()
    if ext == ".jpeg":
        ext = ".jpg"
    if ext not in _PRODUCER_LOGO_ALLOWED_EXTENSIONS:
        raise ValueError(tr("Formato logo non ammesso"))
    if not data or len(data) > _PRODUCER_LOGO_MAX_BYTES:
        raise ValueError(tr("Logo produttore vuoto o troppo grande"))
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
        if not _has_logo(logo_url):
            raise ValueError(tr("Produttore non trovato."))
        return logo_url
    image, ext, _ = _web_logo(logo_url)
    return _store_producer_logo_bytes(image, producer_name, ext)


@bp.get("/uploads/producer-logos/<path:filename>")
@login_required
def producer_logo_file(filename: str):
    safe = secure_filename(filename)
    if safe != filename or not _has_logo(_producer_logo_public_url(safe)):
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
        raise ValueError(tr("Formato immagine articolo non ammesso"))
    if not data or len(data) > _PRODUCER_LOGO_MAX_BYTES:
        raise ValueError(tr("Immagine articolo vuota o troppo grande"))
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
        if not _has_photo(image_url):
            raise ValueError(tr("Articolo non trovato."))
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
            if article.provenance in {item[0] for item in (CATALOGUES | EQUIPMENT).values()}:
                body, ext, _ = _web_logo(article.image_url)
                path = _store_article_image_bytes(body, article.name or article.barcode, ext)
            else:
                path = _localize_article_image(article.image_url, article.name or article.barcode)
            return replace(article, image_url=path)
        except Exception as exc:
            if article.image_url.startswith("/uploads/"):
                return replace(article, image_url="")
            current_app.logger.warning("Article image could not be copied locally for %s: %s", article.barcode, exc)
    return article


@bp.get("/uploads/article-images/<path:filename>")
@login_required
def article_image_file(filename: str):
    safe = secure_filename(filename)
    if safe != filename or not _has_photo(_article_image_public_url(safe)):
        abort(404)
    response = send_from_directory(_article_image_upload_dir(), safe, as_attachment=False)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    if safe.lower().endswith(".svg"):
        response.headers["Content-Security-Policy"] = "default-src 'none'; img-src data:; style-src 'unsafe-inline'; sandbox"
    return response


@bp.app_template_global()
def location_options():
    if "places" not in g:
        g.places = locations.options()
    return g.places


def _selected_location(data):
    uid = data.get("location_id")
    if data.get("location") or ("location_id" in data and (
            not isinstance(uid, str) or (uid and not locations.get(uid)))):
        abort(400, description=tr("Seleziona un’ubicazione dall’elenco."))
    return uid


@bp.get("/locations")
@login_required
def locations_page():
    return render_template("locations.html", places=locations.listing())


@bp.get("/locations/<uid>")
@login_required
def location_detail(uid):
    place = locations.get(uid)
    if not place and re.fullmatch(r"[0-9]{1,10}", uid):
        matches = fetchall("SELECT uid FROM (SELECT * FROM locations WHERE warehouse_id=:active_wh) locations WHERE legacy_id=:key LIMIT 2", {"key":uid})
        if len(matches) == 1:
            return redirect(url_for(".location_detail", uid=matches[0]["uid"]))
    if not place:
        abort(404)
    lots = fetchall("""SELECT b.id,b.batch_code,b.quantity,b.article_barcode,a.name
        FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) b JOIN (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) a ON a.barcode=b.article_barcode
        WHERE b.location_id=:uid ORDER BY lower(a.name),b.id""", {"uid":uid})
    return render_template("location_detail.html", place=place, lots=lots)


@bp.post("/locations")
@bp.post("/api/locations", endpoint="inline_location")
@bp.post("/locations/<uid>/edit")
@login_required
@require_writer
def save_location(uid=None):
    inline = request.path.startswith("/api/")
    try:
        values = locations.fields(*(request.form.get(key, "") for key in ("name","position","notes","building","floor_name","room")))
        with transaction():
            place = locations.save(values, uid)
            _audit("location_edit" if uid else "location_create", place["uid"])
    except ValueError as exc:
        if inline:
            return jsonify(error=str(exc)), 409
        flash(str(exc), "error")
        return redirect(url_for(".location_detail", uid=uid) if uid else url_for(".locations_page"))
    if inline:
        return jsonify(uid=place["uid"], label=place["label"]), 201
    flash(tr("Ubicazione salvata."), "ok")
    return redirect(url_for(".location_detail", uid=place["uid"]))


@bp.post("/locations/<uid>/delete")
@login_required
@require_writer
def delete_location(uid):
    try:
        with transaction():
            locations.remove(uid)
            _audit("location_delete", uid)
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for(".location_detail", uid=uid))
    flash(tr("Ubicazione eliminata."), "ok")
    return redirect(url_for(".locations_page"))


@bp.get("/locations/<uid>/qr.svg")
@login_required
def location_qr(uid):
    import qrcode
    import qrcode.image.svg
    if not locations.get(uid):
        abort(404)
    secure = request.is_secure or request.headers.get("X-Forwarded-Proto","").split(",")[0].strip() == "https"
    address = url_for(".location_detail", uid=uid, _external=True, _scheme="https" if secure else "http")
    svg = qrcode.make(address, image_factory=qrcode.image.svg.SvgPathFillImage)
    response = Response(svg.to_string(), mimetype="image/svg+xml")
    if request.args.get("download") == "1":
        response.headers["Content-Disposition"] = f'attachment; filename="ubicazione-{uid}.svg"'
    return response


@bp.route("/operators/producers", methods=["GET", "POST"])
@login_required
def producers_page():
    if request.method == "POST":
        if not getattr(current_user, "can_write", False):
            abort(403)
        name = request.form.get("name", "").strip()
        if not name:
            flash(tr("Nome produttore obbligatorio."), "error")
        else:
            logo_url = request.form.get("logo_url", "").strip()
            logo_file = request.files.get("logo_file")
            try:
                if logo_file and logo_file.filename:
                    logo_url = _save_producer_logo_file(logo_file, name)
                else:
                    logo_url = _localize_producer_logo(logo_url, name)
            except Exception as exc:
                flash(tr('Logo produttore non copiato localmente: {}', exc), "error")
                return redirect(url_for("store_organizer.producers_page"))
            with transaction():
                old = get_brand(name) or {}
                if old and request.form.get("new_only"):
                    flash(tr("Produttore già registrato. Completa i campi dalla sua scheda."), "error")
                    return redirect(url_for(".brand_detail", brand=name))
                upsert_brand(name,
                    website_url=profiles.web_link(request.form.get("website_url")) or old.get("website_url"),
                    logo_url=logo_url or old.get("logo_url"),
                    source_url=profiles.web_link(request.form.get("source_url")) or old.get("source_url"),
                    raw_payload={"source": "producer_management"})
                profiles.save(name, old, {k:v for k,v in request.form.items() if v.strip()})
            _audit("producer_upsert", name)
            flash(tr("Produttore salvato."), "ok")
        return redirect(url_for("store_organizer.producers_page"))
    return render_template("producers.html", producers=list_brands(), fields=profiles.FIELDS)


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
        flash(tr("Produttore non trovato."), "error")
        return redirect(url_for("store_organizer.index"))
    return render_template("brand_detail.html", brand=summary, fields=profiles.FIELDS)


@bp.post("/brands/<path:brand>/update")
@login_required
@require_writer
def update_brand_route(brand: str):
    name = brand.strip()
    old = get_brand(name) or {}
    website_url = profiles.web_link(request.form.get("website_url", old.get("website_url")))
    logo_url = request.form.get("logo_url", old.get("logo_url") or "").strip()
    source_url = profiles.web_link(request.form.get("source_url", old.get("source_url"))) or website_url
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
        flash(tr('Logo produttore non copiato localmente: {}', exc), "error")
        return redirect(url_for("store_organizer.brand_detail", brand=name))
    with transaction():
        updated = update_brand_metadata(name, website_url=website_url, logo_url=logo_url, source_url=source_url, clear_logo=clear_logo)
        profiles.save(name, old, request.form)
    if not updated:
        flash(tr("Produttore non trovato o nome non valido."), "error")
        return redirect(url_for("store_organizer.index"))
    if old_logo and (clear_logo or (logo_url and logo_url != old_logo)):
        _delete_local_producer_logo_url(old_logo)
    _audit("brand_update", name, website_url)
    flash(tr("URL e logo del produttore aggiornati."), "ok")
    return redirect(url_for("store_organizer.brand_detail", brand=name))


@bp.post("/brands/<path:brand>/logo/delete")
@login_required
@require_writer
def delete_brand_logo_route(brand: str):
    name = brand.strip()
    old_logo = (get_brand_summary(name) or {}).get("image_url", "")
    old = get_brand(name) or {}
    updated = update_brand_metadata(name, website_url=old.get("website_url"), source_url=old.get("source_url"), clear_logo=True)
    if not updated:
        flash(tr("Produttore non trovato o nome non valido."), "error")
        return redirect(url_for("store_organizer.index"))
    _delete_local_producer_logo_url(old_logo)
    _audit("brand_logo_delete", name)
    flash(tr("Logo del produttore eliminato."), "ok")
    return redirect(url_for("store_organizer.brand_detail", brand=name))


def _web_enabled():
    return _is_plugin_enabled("google_web_search", "lookup") and _config_bool("provider.google_web.enabled","1")


def _web_candidates(name, provider):
    rows = company_web.wikidata(name) if provider == "wikidata" else _google_brand_candidates(name)
    return [row for row in rows if profiles.web_link(row.get("url"))][:5]


def _web_logo(url):
    _, content_type, image = company_web.fetch(url, _PRODUCER_LOGO_MAX_BYTES)
    ext = _PRODUCER_LOGO_ALLOWED_TYPES.get(content_type)
    if not ext:
        raise ValueError(tr("Formato logo non supportato."))
    if ext == ".svg":
        image = _sanitize_svg_logo(image)
    return image, ext, content_type


@bp.post("/api/brands/web")
@login_required
@require_writer
def company_preview():
    import base64
    if not _web_enabled():
        return jsonify(error=tr("Ricerca web disattivata in Amministrazione.")), 403
    name = request.form.get("name","").strip()
    url = profiles.web_link(request.form.get("url"))
    try:
        if request.form.get("url"):
            if not url:
                return jsonify(error=tr("Verifica l’URL del sito.")), 400
            data = company_web.inspect_site(url)
            preview = ""
            if data.get("logo_url"):
                try:
                    image, _, mime = _web_logo(data["logo_url"])
                    preview = f"data:{mime};base64," + base64.b64encode(image).decode("ascii")
                except company_web.ERRORS:
                    data.pop("logo_url")
            return jsonify(data=data, preview=preview)
        if not name or len(name)>200:
            return jsonify(error=tr("Inserisci il nome del produttore.")), 400
        return jsonify(candidates=_web_candidates(name,request.form.get("provider")))
    except company_web.ERRORS:
        return jsonify(error=tr("Fonte non raggiungibile o non consentita. Prova un altro sito.")), 422


def _complete_producer(name, website, data, logo):
    """Re-read under a write lock, even if a different operator created the row during the lookup."""
    with transaction():
        db.execute("INSERT INTO brands(warehouse_id, name) VALUES (:active_wh, :name) ON CONFLICT(warehouse_id,name) DO NOTHING", {"name":name})
        if db.database_backend() == "postgresql":
            fetchone("SELECT name FROM (SELECT * FROM brands WHERE warehouse_id=:active_wh) brands WHERE name=:name FOR UPDATE", {"name":name})
        row = get_brand(name)
        if row.get("website_url") and row["website_url"] != website:
            raise ValueError(tr("Il sito è cambiato durante la ricerca. Riprova."))
        changes = {k:v for k,v in data.items() if k in profiles.FIELDS and v and not profiles.read(row).get(k)}
        if changes:
            profiles.save(name,row,changes,fill=True)
        existing = get_brand_summary(name)
        new_logo = ""
        if logo and not existing["image_url"]:
            new_logo = _store_producer_logo_bytes(logo[0],name,logo[1])
        values = {k:data.get(k) or website for k in ("website_url","source_url") if not row.get(k)}
        if values or new_logo:
            db.execute("""UPDATE brands SET website_url=:website, source_url=:source, logo_url=:logo,
                          updated_at=CURRENT_TIMESTAMP WHERE warehouse_id=:active_wh AND name=:name""",
                       dict(name=name, website=row["website_url"] or website,
                            source=row["source_url"] or data.get("source_url") or website,
                            logo=row["logo_url"] or new_logo))
            if new_logo:
                db.execute("""UPDATE articles SET brand_image_url=:logo
                              WHERE warehouse_id=:active_wh AND brand=:name AND coalesce(brand_image_url,'')=''""",dict(name=name,logo=new_logo))
        count = len(changes) + len(values) + bool(new_logo)
        _audit("brand_refresh", name)
        return count


@bp.post("/brands/<path:brand>/refresh")
@login_required
@require_writer
def refresh_brand(brand: str):
    name = brand.strip()
    current = get_brand_summary(name)
    if not current:
        abort(404)
    if not _web_enabled():
        abort(403)
    back = redirect(url_for(".brand_detail",brand=name))
    website = current.get("website_url") or profiles.web_link(request.form.get("url"))
    try:
        if not website:
            candidates = _web_candidates(name,"google")
            if len(candidates)!=1:
                flash(tr("Seleziona il sito corretto nella ricerca web e conferma il completamento."), "error")
                return back
            website = candidates[0]["url"]
        data = company_web.inspect_site(website)
        logo = None
        if data.get("logo_url") and not current["image_url"]:
            try:
                logo = _web_logo(data["logo_url"])
            except company_web.ERRORS:
                flash(tr("Logo non disponibile. Gli altri dati sono stati verificati."), "error")
        count = _complete_producer(name,website,data,logo)
        flash(tr('Campi completati dal web · {}. Dati esistenti conservati.', count), "ok")
    except company_web.ERRORS:
        flash(tr("Impossibile completare la scheda. Verifica il sito e riprova."), "error")
    return back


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
            if image_url.startswith("/uploads/"):
                abort(404)
            current_app.logger.warning("Article image could not be copied locally while updating %s: %s", barcode, exc)
    with transaction():
        article = update_article_details(barcode, request.form.get("name", "").strip(),
                                         request.form.get("description", "").strip(), image_url)
        if article:
            stock_codes.save(article["barcode"], request.form)
    if not article:
        flash(tr("Articolo non trovato."), "error")
        return redirect(url_for("store_organizer.index"))
    _audit("article_update", barcode, "name_description_image")
    flash(tr("Dati articolo aggiornati."), "ok")
    return redirect(url_for("store_organizer.article_detail", barcode=barcode))


def _quantity(value):
    raw = str(value).strip()
    if not re.fullmatch(r"[0-9]{1,10}", raw) or int(raw) > 2147483647:
        abort(400, description=tr("La quantità deve essere un intero non negativo."))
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
        location_id=_selected_location(request.form),
        purchase_currency=_purchase_currency(request.form),
        purchase_url=request.form.get("purchase_url",""),
    )
    if not batch:
        flash(tr("Impossibile creare il batch: articolo non trovato."), "error")
    else:
        _audit("batch_create", str(batch["id"]), barcode)
        flash(tr("Batch aggiunto correttamente."), "ok")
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
        request.form.get("serial_numbers"),
        request.form.get("notes", existing.get("notes") or ""),
        delete_if_zero=get_config("articles.delete_zero_quantity_batches", "0") == "1",
        location_id=_selected_location(request.form),
        purchase_currency=_purchase_currency(request.form) if "purchase_currency" in request.form else None,
        batch_code=request.form.get("batch_code", existing.get("batch_code") or ""),
        purchase_url=request.form.get("purchase_url"),
        purchase_unit_price=request.form.get("purchase_unit_price", existing.get("purchase_unit_price") or ""),
        expected=_expected(existing, request.form),
    )
    _audit("batch_update", str(batch_id), "deleted" if batch and batch.get("deleted") else "updated")
    flash(tr("Batch eliminato perché la quantità è 0.") if batch and batch.get("deleted") else tr("Batch aggiornato."), "ok")
    target_barcode = (batch or existing).get("article_barcode")
    return redirect(request.form.get("return_to") or url_for("store_organizer.article_detail", barcode=target_barcode))


def _batch_return_url(barcode=None, batch_id=None):
    # A forced inventory fragment overrides the restored row in WebKit.
    # Preserve the catalog filters or return to the originating detail page.
    target = request.form.get("return_to", "")
    allowed = {url_for(".index")}
    if barcode:
        allowed.add(url_for(".article_detail", barcode=barcode))
    if batch_id is not None:
        allowed.add(url_for(".batch_detail", batch_id=batch_id))
    return target if target.partition("?")[0] in allowed else None


@bp.post("/batches/<int:batch_id>/delete")
@login_required
@require_writer
def delete_batch_route(batch_id: int):
    existing = get_article_batch(batch_id)
    if not existing:
        flash(tr("Batch non trovato."), "error")
        return redirect(_batch_return_url() or url_for(".index"))
    deleted = delete_article_batch(batch_id)
    _audit("batch_delete", str(batch_id), existing.get("article_barcode", ""))
    flash(tr("Batch eliminato.") if deleted else tr("Batch non eliminato."), "ok" if deleted else "error")
    return redirect(_batch_return_url(existing["article_barcode"]) or
                    url_for(".article_detail", barcode=existing["article_barcode"], _anchor="batches"))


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
        None,
        existing.get("notes") or "",
        removed_serials=request.form.getlist("remove_serials"), expected=_expected(existing, request.form),
        delete_if_zero=get_config("articles.delete_zero_quantity_batches", "0") == "1",
    )
    _audit("batch_quantity_update", str(batch_id), "deleted" if batch and batch.get("deleted") else str(request.form.get("quantity", "")))
    flash(tr("Batch eliminato perché la quantità è 0.") if batch and batch.get("deleted") else tr("Quantità batch aggiornata."), "ok")
    if batch and batch.get("deleted"):
        return redirect(_batch_return_url(existing["article_barcode"]) or
                        url_for(".article_detail", barcode=existing["article_barcode"], _anchor="batches"))
    return redirect(_batch_return_url(existing["article_barcode"], batch_id) or
                    url_for(".index", _anchor="inventory-list"))


@bp.post("/api/batches/<int:batch_id>")
@login_required
@require_writer
def api_update_batch(batch_id: int):
    existing = get_article_batch(batch_id)
    if not existing:
        return jsonify({"status": "error", "error": tr("Batch non trovato.")}), 404
    payload = request.get_json(silent=True) or request.form
    batch = update_article_batch(
        batch_id,
        _quantity(payload.get("quantity", existing.get("quantity") or 0)),
        payload.get("batch_date", existing.get("batch_date") or ""),
        payload.get("serial_numbers"),
        payload.get("notes", existing.get("notes") or ""),
        delete_if_zero=get_config("articles.delete_zero_quantity_batches", "0") == "1",
        location_id=_selected_location(payload),
        batch_code=payload.get("batch_code") if "batch_code" in payload else None,
        purchase_url=payload.get("purchase_url"),
        purchase_unit_price=payload.get("purchase_unit_price") if "purchase_unit_price" in payload else None,
        expected=_expected(existing, payload),
        removed_serials=(request.form.getlist("remove_serials") if "remove_serials" in request.form
                         else payload.get("remove_serials")),
    )
    article = db_get_article(existing["article_barcode"])
    _audit("batch_api_update",str(batch_id),"deleted" if batch and batch.get("deleted") else "updated")
    return jsonify({"status": "ok", "batch": batch, "article": article, "deleted": bool(batch and batch.get("deleted"))})


@bp.get("/batches/<int:batch_id>")
@login_required
def batch_detail(batch_id: int):
    batch = get_article_batch(batch_id)
    if not batch:
        flash(tr("Batch non trovato."), "error")
        return redirect(url_for("store_organizer.index"))
    return render_template("batch_detail.html", batch=batch,prices=_batch_offer(batch))


def _batch_offer(batch):
    stored = json.loads(batch.get("offer_data") or "{}")
    article = db_get_article(batch["article_barcode"])
    shared = article.get("shared") or {}
    stored["fallback"] = shared.get("url","")
    stored["source"] = stored.get("link") or stored["fallback"]
    stored["original"] = shared
    stored.setdefault("history",[])
    return stored


@bp.post("/batches/<int:batch_id>/offer")
@login_required
@require_writer
def batch_offer(batch_id):
    from itsdangerous import BadData, URLSafeTimedSerializer
    signer = URLSafeTimedSerializer(current_app.secret_key,salt="batch-offer-v1")
    batch = get_article_batch(batch_id)
    if not batch:
        abort(404)
    action = request.form.get("action")
    link = shared_products.first_link(request.form.get("link",""))
    if action=="preview":
        try:
            if not link:
                raise ValueError
            page = shared_products.get_page(link)
            item = {key:page[key] for key in ("name","ids","offer","observed","shared_url","final_url")}
            if not item["offer"]:
                raise ValueError
            state = _batch_offer(batch)
            signed = signer.dumps([batch_id, current_user.get_id(), inventree_inventory.fingerprint(state), item])
            return render_template("batch_detail.html",batch=batch,prices=state,proposal=item,proof=signed)
        except company_web.ERRORS:
            flash(tr("Offerta non leggibile. Nessuna modifica salvata."), "error")
            return redirect(url_for(".batch_detail",batch_id=batch_id,_anchor="offer"))
    if action not in ("save","reset","confirm") or (action=="save" and not link):
        abort(400)
    with transaction():
        if db.database_backend()=="postgresql":
            fetchone("SELECT id FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches WHERE id=:id FOR UPDATE",dict(id=batch_id))
        batch = get_article_batch(batch_id)
        if not batch:
            abort(404)
        state = _batch_offer(batch)
        if action=="confirm":
            try:
                bid, user, revision, item = signer.loads(request.form.get("proof",""),max_age=900)
            except BadData:
                abort(409)
            if (bid,user,revision)!=(batch_id,current_user.get_id(),inventree_inventory.fingerprint(state)):
                abort(409)
            state["history"].insert(0,item)
            link = item["shared_url"]
        db.execute("UPDATE article_batches SET offer_data=:value WHERE warehouse_id=:active_wh AND id=:id",
                   dict(id=batch_id,value=json.dumps({"link":"" if action=="reset" else link,
                                                     "history":state["history"]},ensure_ascii=False)))
        _audit("batch_offer_"+action,str(batch_id))
    flash(tr("Offerta aggiornata. Prezzo d’acquisto e giacenza invariati."), "ok")
    return redirect(url_for(".batch_detail",batch_id=batch_id,_anchor="offer"))


@bp.post("/batches/<int:batch_id>/documents")
@login_required
@require_writer
def upload_batch_document(batch_id: int):
    batch = get_article_batch(batch_id)
    if not batch:
        abort(404)
    file = request.files.get("document")
    if not file or not file.filename:
        flash(tr("Seleziona un documento PDF o JPG."), "error")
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
        flash(tr("Seleziona un PDF, JPG o PNG valido."), "error")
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
    flash(tr("Documento caricato correttamente."), "ok")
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
        return jsonify({"status": "error", "error": tr("Nome articolo o query obbligatoria.")}), 400
    if not _is_plugin_enabled("google_web_search", "lookup"):
        return jsonify({"status": "error", "error": tr("Plugin Google Web Search non abilitato.")}), 403
    link = _google_search_link_for(query, "article_name")
    return jsonify({"status": "ok", **link})


@bp.get("/api/google/brand-search-url")
@login_required
def google_brand_search_url():
    brand = (request.args.get("q") or request.args.get("brand") or "").strip()
    if not brand:
        return jsonify({"status": "error", "error": tr("Nome produttore obbligatorio.")}), 400
    if not _is_plugin_enabled("google_web_search", "lookup"):
        return jsonify({"status": "error", "error": tr("Plugin Google Web Search non abilitato.")}), 403
    link = _google_search_link_for(f"{brand} brand logo", "brand_name")
    return jsonify({"status": "ok", **link})


@bp.get("/api/brands/assist")
@login_required
def api_brand_assist():
    brand = (request.args.get("q") or request.args.get("brand") or "").strip()
    if not brand:
        return jsonify({"status": "error", "error": tr("Nome produttore obbligatorio.")}), 400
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
        return jsonify({"status": "error", "error": tr("Nome produttore obbligatorio.")}), 400
    if website_url and not logo_url:
        logo_url = _extract_logo_from_url(website_url)
    if logo_url:
        try:
            logo_url = _localize_producer_logo(logo_url, name)
        except Exception as exc:
            return jsonify({"status": "error", "error": tr('Logo produttore non copiato localmente: {}', exc)}), 400
    brand = upsert_brand(name, website_url=website_url, logo_url=logo_url, source_url=source_url, raw_payload={"confirmed_by": "user"})
    _audit("brand_confirm", name, website_url)
    return jsonify({"status": "ok", "brand": brand})


@bp.route("/api/google/name-lookup", methods=["GET", "POST"])
@login_required
def google_name_lookup():
    name = (request.args.get("q") or request.args.get("name") or "").strip()
    if not name:
        return jsonify({"status": "error", "error": tr("Nome articolo obbligatorio.")}), 400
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
            "error": tr("Sono stati rilevati possibili codici EAN/GTIN dai risultati Google o dalle pagine candidate, ma nessun provider ha trovato automaticamente l'articolo."),
            "parsed": parsed,
            "lookups": lookup_attempts,
            "google": link,
            "search_links": search_links,
            "ean_candidates": ean_candidates,
        })
    return jsonify({
        "found": False,
        "manual_required": bool(getattr(current_user, "can_write", False)),
        "error": tr("Nessun EAN/GTIN rilevato automaticamente nel nome, nei risultati Google disponibili o nelle pagine candidate. Inserisci manualmente i dati se necessario."),
        "parsed": parsed,
        "google": link,
        "search_links": search_links,
        "ean_candidates": [],
    })


@bp.post("/api/product-link")
@bp.post("/api/amazon-share")
@login_required
@require_writer
def shared_product():
    value = request.form.get("link","")
    link = shared_products.first_link(value)
    url, asin = amazon_share.shared_link(link)
    if not link or (request.path.endswith("amazon-share") and not url):
        return jsonify(error=tr("Incolla il link di condivisione a un prodotto.")),400
    if asin and (local := db_get_article(asin)):
        return jsonify(existing=url_for(".article_detail",barcode=local["barcode"]))
    try:
        article = shared_products.get_page(link)
        if article["barcode"] and (local := db_get_article(article["barcode"])):
            return jsonify(existing=url_for(".article_detail",barcode=local["barcode"]))
        return jsonify(article=shared_products.preview(article))
    except company_web.ERRORS:
        return jsonify(asin=asin,error=tr("Pagina pubblica non disponibile o ambigua. Incolla il testo della scheda oppure usa un catalogo abilitato.")),422


@bp.post("/api/equipment")
@login_required
@require_writer
def equipment_preview():
    if not _is_plugin_enabled("icecat","lookup"):
        abort(403)
    brand = request.form.get("brand","").strip()
    code = request.form.get("mpn","").strip()
    if not brand or not code or len(brand)>128 or len(code)>128:
        return jsonify(error=tr("Indica marca e codice produttore.")),400
    try:
        result = EquipmentPlugin(plugin_manager.lookup_service,"icecat").icecat(code,brand)
        return jsonify(article=result.article.__dict__)
    except (ValueError,TypeError,AttributeError,KeyError,requests.RequestException):
        return jsonify(error=tr("Nessuna corrispondenza esatta. Verifica marca, MPN e configurazione Icecat.")),422


@bp.post("/api/labels/catalog")
@login_required
@require_writer
def label_catalog():
    code = request.form.get("code","").strip()
    parsed = parse_code_payload(code)
    if parsed["type"] not in ("barcode","asin"):
        return jsonify(error=tr("GTIN o ASIN non valido. Verifica il codice.")), 400
    code = parsed["value"]
    if stock_codes.matches(code):
        return jsonify(error=tr("Articolo già presente nel magazzino.")), 409
    _, results = plugin_manager.lookup(code)
    match = next((r for r in results if r.found and r.article),None)
    if not match:
        return jsonify(error=tr("Nessuna corrispondenza nei cataloghi attivi."))
    return jsonify(source=match.source,article={key:getattr(match.article,key) for key in
                                              ("name","brand","category","description")})


@bp.post("/api/product-code")
@login_required
def scan_product_code():
    code = request.form.get("code", "")[:4096].strip()
    target = _local_scan(code, "local")
    return target if target is not None else get_article(code)


@bp.route("/api/articles/<path:code>", methods=["GET", "POST"])
@login_required
def get_article(code: str):
    parsed = parse_code_payload(code)
    if parsed["type"] == "empty":
        return jsonify({"found": False, "error": tr("Codice vuoto o non valido")}), 400

    rows = stock_codes.matches(code, parsed["value"])
    if len(rows) > 1:
        return _choices(rows)
    local_article = db_get_article(rows[0]["barcode"]) if rows else None
    if local_article is not None:
        if not current_user.can_write:
            for batch in local_article["batches"]:
                batch["documents"] = []
                batch.pop("purchase_url",None)
        return jsonify({
            "found": True,
            "source": local_article.get("source") or tr("database locale"),
            "article": local_article,
            "lookups": [{"found": True, "source": tr("database locale")}],
            "parsed": parsed,
        })

    if not getattr(current_user, "can_write", False):
        return jsonify({"found": False, "code": code, "error": tr("Ruolo Writer o Admin richiesto per recuperare e registrare nuovi articoli dal web"), "parsed": parsed, "manual_required": False}), 403

    shared = _reuse_lookup(parsed["value"])
    if shared:
        return jsonify(found=True, persisted=True, source="catalog", article=shared, lookups=[], parsed=parsed)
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
        "code": parsed["value"],
        "search_links": [{"source":r.source,"search_url":r.raw_payload["search_url"]} for r in external_results
                         if isinstance(r.raw_payload,dict) and r.raw_payload.get("search_url")],
        "lookups": [result.to_dict() for result in external_results],
        "parsed": parsed,
        "manual_required": bool(getattr(current_user, "can_write", False)),
        "error": tr("Nessun provider web ha trovato dati sufficienti. Compila manualmente il nuovo articolo."),
    }), 404


def _purchase_currency(payload):
    currency = (payload.get("purchase_currency") or "").strip().upper()
    if currency and not re.fullmatch("[A-Z]{3}",currency):
        abort(400, tr("Valuta non valida."))
    return currency


@bp.app_template_global("stock_revision_for")
def _stock_revision(article):
    return inventree_inventory.fingerprint([article["barcode"], article["quantity"],
                                          [[r["id"], r["quantity"], r["batch_code"], r["location"], r["serial_numbers"]]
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
            flash(tr("Giacenze cambiate nel frattempo. Ricontrolla i valori."), "error")
        else:
            batches = article["batches"]
            if batches:
                total = 0
                for batch in batches:
                    bid = batch["id"]
                    key = f"batch_{bid}" if len(batches) > 1 else "quantity"
                    amount = _quantity(request.form.get(key))
                    total += amount
                    if total > 2147483647:
                        abort(400)
                    removed = request.form.getlist(f"out_{bid}")
                    if amount != batch["quantity"] or removed:
                        kept = stock_codes.remaining(batch, amount, removed)
                        db.execute("""UPDATE article_batches SET quantity=:q,serial_numbers=:kept,
                                      updated_at=CURRENT_TIMESTAMP WHERE warehouse_id=:active_wh AND id=:id""",
                                   {"q":amount, "kept":kept, "id":bid})
                        if removed:
                            _audit("batch_dispatch", str(bid), str(len(removed)))
                db._sync_article_quantity_from_batches(barcode)
            else:
                update_article_quantity(barcode, _quantity(request.form.get("quantity")),
                                        location_id=_selected_location(request.form),
                                        serial_numbers=request.form.get("serial_numbers", ""), purchase_url=request.form.get("purchase_url",""))
            _audit("article_stock", barcode, f"{article['quantity']} -> {db_get_article(barcode)['quantity']}")
            flash(tr("Giacenza aggiornata."), "ok")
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
        saved = update_article_quantity(barcode, quantity, quantity_date,
                                        location_id=_selected_location(payload),
                                        serial_numbers=payload.get("serial_numbers", ""), purchase_url=payload.get("purchase_url",""))
    except ValueError as exc:
        return jsonify(error=str(exc)), 409
    if not saved:
        return jsonify(error=tr("Articolo non trovato.")), 404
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
                return jsonify(error=tr("Conferma esplicita richiesta per eliminare l’articolo.")), 409
            deleted = delete_article(barcode)
            if deleted:
                _audit("article_delete", barcode)
    except ValueError as exc:
        return jsonify(error=str(exc), deleted=False), 409
    return jsonify({"status": "ok" if deleted else "not_found", "deleted": deleted, "barcode": barcode}), (200 if deleted else 404)


def _replace_categories(barcode, raw_ids, expected=None):
    if not isinstance(raw_ids, list) or not all(re.fullmatch(r"[1-9][0-9]{0,8}", str(x)) for x in raw_ids):
        raise ValueError(tr("Seleziona categorie valide."))
    ids = sorted({int(x) for x in raw_ids})
    with transaction():
        db._lock_categories()
        key = normalize_barcode(barcode)
        if not db.fetchone("SELECT barcode FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) articles WHERE barcode=:key", {"key":key}):
            abort(404)
        if expected is not None and expected != ",".join(map(str, db.get_article_category_ids(key))):
            raise stock_codes.Conflict(tr("Le categorie sono cambiate. Controlla la scheda e riprova."))
        if any(not db.get_category(cid) for cid in ids):
            raise stock_codes.Conflict(tr("La categoria è cambiata. Selezionala di nuovo."))
        assign_article_categories(key, ids)
        db.execute("""UPDATE articles SET category=(SELECT name FROM (SELECT * FROM categories WHERE warehouse_id=:active_wh) categories WHERE id=:id),
                      updated_at=CURRENT_TIMESTAMP WHERE warehouse_id=:active_wh AND barcode=:key""", {"key":key, "id":ids[0]})
        _audit("article_categories_update", key, ",".join(map(str,ids)))


@bp.post("/bulk")
@login_required
@require_writer
def bulk_editor():
    action = request.form.get("action")
    back = request.form.get("back", "")
    if not re.fullmatch(r"/(?:articles(?:/[\w-]+)?|inventory|locations/[a-f0-9]{32})(?:\?[^\r\n]*)?", back):
        back = url_for(".index")
    try:
        with transaction(snapshot=True):
            editor = bulk.prepare(action, request.form.get("kind"), request.form.getlist("selected"))
            return render_template("bulk.html", action=action, back=back, **editor)
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(back, 303)


@bp.post("/api/bulk/<stage>")
@login_required
@require_writer
def bulk_change(stage):
    if stage not in ("review", "apply"):
        abort(404)
    applying = stage == "apply"
    body = request.get_json()
    if not isinstance(body, dict) or (applying and (body.get("confirm") is not True
            or not isinstance(body.get("receipt"), str))):
        return jsonify(error=tr("Vedi il riepilogo e conferma le modifiche.")), 400
    signer = URLSafeSerializer(current_app.secret_key, salt="inventory-bulk-review")
    try:
        with transaction(snapshot=not applying):
            plan = bulk.plan(body, lock=applying)
            reviewed = [current_user.get_id(), inventree_inventory.fingerprint(plan)]
            if not applying:
                return jsonify(receipt=signer.dumps(reviewed),
                               summary=render_template("_bulk_review.html", plan=plan))
            if signer.loads(body["receipt"]) != reviewed:
                raise stock_codes.Conflict(tr("Il riepilogo è cambiato. Controlla di nuovo prima di confermare."))
            changed = 0
            for row in plan["rows"]:
                if plan["action"] == "categories":
                    if row["ids"] == row["previous"]:
                        continue
                    _replace_categories(row["barcode"], row["ids"], ",".join(map(str, row["previous"])))
                else:
                    target = db.transfer_batch(row["id"], plan["destination"], row["amount"],
                                               row["available"], row["origin"], row["moved"])
                    _audit("batch_transfer", str(row["id"]),
                           f"{row['origin'] or '-'} -> {plan['destination']}, qty={row['amount']}, lot={target}")
                changed += 1
    except (BadSignature, LookupError):
        return jsonify(error=tr("Il riepilogo è cambiato. Controlla di nuovo prima di confermare.")), 409
    except stock_codes.Conflict:
        raise
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    if plan["action"] == "categories":
        flash(tr("Articoli aggiornati: {}", changed), "ok")
    else:
        flash(tr("Lotti trasferiti: {}. Unità spostate: {}.", changed, plan["total"]), "ok")
    return jsonify(changed=changed, total=plan.get("total"))


@bp.post("/articles/<path:barcode>/categories")
@login_required
@require_writer
def edit_categories(barcode):
    try:
        _replace_categories(barcode, request.form.getlist("category_ids"), request.form.get("previous", "-"))
    except ValueError as exc:
        flash(str(exc), "error")
    else:
        flash(tr("Categorie dell’articolo aggiornate."), "ok")
    return redirect(url_for(".article_detail", barcode=barcode, _anchor="article-categories"), 303)


@bp.post("/api/articles/<path:barcode>/categories")
@login_required
@require_writer
def api_assign_article_categories(barcode: str):
    payload = request.get_json(silent=True) if request.is_json else request.form
    raw_ids = payload.get("category_ids", []) if hasattr(payload, "get") else []
    if not request.is_json and len(request.form.getlist("category_ids")) > 1:
        raw_ids = request.form.getlist("category_ids")
    if isinstance(raw_ids, str):
        raw_ids = [item.strip() for item in raw_ids.replace(";", ",").split(",") if item.strip()]
    try:
        _replace_categories(barcode, raw_ids)
    except stock_codes.Conflict:
        raise
    except ValueError as exc:
        return jsonify({"status": "error", "error": str(exc)}), 400
    return jsonify({"status": "ok", "article": db_get_article(barcode)})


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
        return jsonify({"status": "error", "error": tr("Il nome categoria è obbligatorio.")}), 400
    category_id_raw = payload.get("id") or None
    category_id = int(category_id_raw) if str(category_id_raw or "").strip().isdigit() else None
    parent_raw = (payload.get("parent_id") or "").strip() if hasattr(payload.get("parent_id"), "strip") else payload.get("parent_id")
    parent_id = int(parent_raw) if str(parent_raw or "").strip().isdigit() else None
    if any(str(payload.get(k) or "").strip() and not re.fullmatch(r"[1-9][0-9]{0,8}", str(payload[k]))
           for k in ("parent_id","id")):
        return jsonify(error=tr("Selezione categoria non valida.")), 400
    saved_id = db.save_category(name=name, description=(payload.get("description") or "").strip(), color=(payload.get("color") or "").strip(), category_id=category_id, parent_id=parent_id)
    _audit("category_upsert", str(saved_id or ""), name)
    return jsonify({"status": "ok", "category_id": saved_id, "category":db.get_category(saved_id)})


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
    import json
    from .product_photo import preview
    try:
        jpeg, isolated, corners = preview(
            request.files.get("photo"), request.form.get("cut") != "0",
            request.form.get("enhance") != "0", request.form.get("x"), request.form.get("y"),
            request.form.get("corners"))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    headers = {"Cache-Control": "private, no-store", "X-Product-Isolated": str(int(isolated))}
    if corners is not None:
        headers["X-Photo-Corners"] = json.dumps(corners)
    return Response(jpeg, mimetype="image/jpeg", headers=headers)


@bp.post("/api/articles/recognize")
@login_required
@require_writer
def recognize_article():
    if request.form.get("vision") == "1" and request.form.get("vision_revision", "") != vision.config()["revision"]:
        return jsonify(error=tr("Il provider è cambiato. Ricarica e verifica la destinazione prima di inviare le foto.")), 409
    try:
        result = labels.recognize(request.files.getlist("photos"), use_vision=request.form.get("vision") == "1")
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    for option in result["candidates"].get("barcode", []):
        code = normalize_barcode(option["value"])
        option["normalized"] = code
        rows = stock_codes.matches(option["value"], code, lots=False)
        if len(rows) > 1:
            option["matches"] = rows
            continue
        target = rows[0]["barcode"] if rows else code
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
    location_id = _selected_location(data)
    barcode = normalize_barcode(data.get("barcode", ""))
    quantity = _quantity(data.get("quantity"))
    serials = data.get("serial_numbers", "").strip()
    if not quantity or not barcode:
        return jsonify(error=tr("Per caricare un lotto serve una quantità positiva.")), 400
    with transaction():
        stock = label_stock(barcode, lock=True)
        if (not stock or stock["name"] != data.get("existing")
                or str(stock["quantity"]) != data.get("previous")
                or str(stock["last_batch"]) != data.get("last_batch")):
            return jsonify(error=tr("Scheda o giacenza cambiata. Ripeti la lettura prima di caricare il lotto."),
                           barcode=barcode), 409
        if stock["quantity"] + quantity > 2147483647:
            return jsonify(error=tr("La quantità totale supera il limite consentito.")), 400
        if serials:
            submitted = [part.strip().casefold() for part in serials.splitlines() if part.strip()]
            rows = fetchall("SELECT serial_numbers FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches WHERE article_barcode=:barcode",
                            {"barcode": barcode})
            used = {part.strip().casefold() for row in rows
                    for part in (row["serial_numbers"] or "").splitlines() if part.strip()}
            if len(set(submitted)) != len(submitted) or used.intersection(submitted):
                return jsonify(error=tr("Seriale già presente. Verifica i lotti dell’articolo."), barcode=barcode), 409
        batch = create_article_batch(barcode, quantity, data.get("quantity_date", ""), serials,
                                     batch_code=data.get("batch_code", "").strip(), location_id=location_id, purchase_url=data.get("purchase_url",""))
        _audit("batch_label_create", str(batch["id"]), barcode)
    return jsonify(barcode=barcode, url=url_for("store_organizer.article_detail", barcode=barcode)), 201


@bp.post("/api/articles/from-label")
@login_required
@require_writer
def save_label_article():
    # The operator submits reviewed fields. No raw OCR or QR payload is persisted.
    data = request.form
    location_id = _selected_location(data)
    barcode = normalize_barcode(data.get("barcode", ""))
    name = data.get("name", "").strip()
    if not barcode or not name:
        return jsonify(error=tr("Compila il codice e il nome articolo.")), 400
    quantity = _quantity(data.get("quantity", 0))
    serials = data.get("serial_numbers", "").strip()
    lot = data.get("batch_code", "").strip()
    if not quantity and (lot or serials or location_id or data.get("purchase_url")):
        return jsonify(error=tr("Indica la quantità per salvare il lotto con ubicazione e seriali.")), 400
    description = data.get("description", "").strip()
    model = data.get("model", "").strip()
    raw_code = data.get("barcode", "").strip()
    lines = [description]
    if model:
        lines.append("Modello: " + model)
    if raw_code != barcode:
        lines.append("Codice etichetta: " + raw_code)
    with transaction():
        rows = stock_codes.matches(raw_code, barcode, lots=False)
        if len(rows) > 1:
            return _choices(rows)
        owner = rows[0]["barcode"] if rows else barcode
        if owner != barcode:
            return jsonify(error=tr("Codice già associato a una scheda."), barcode=owner), 409
        warehouse_catalog.lock_code(barcode)
        reuse = warehouse_catalog.decide(barcode)
        inserted = fetchone("INSERT INTO articles (warehouse_id, barcode, name) VALUES (:active_wh, :code, :name) "
                            "ON CONFLICT(warehouse_id,barcode) DO NOTHING RETURNING barcode",
                            {"code": barcode, "name": name})
        if not inserted:
            return jsonify(error=tr("Codice già presente. Apri la scheda per aggiungere un lotto."), barcode=barcode), 409
        image_url = ""
        file = request.files.get("image_file")
        if not reuse and file and file.filename:
            try:
                jpeg = labels.product_image(file)
            except ValueError as exc:
                abort(400, description=str(exc))
            image_url = _store_article_image_bytes(jpeg, name, ".jpg")
        category = _initial_category(data)
        article = Article(barcode, name, brand=data.get("brand", "").strip(),
                          category=category["name"],
                          description="\n".join(filter(None, lines)), image_url=image_url,
                          provenance="Etichetta verificata")
        upsert_article(article, source="Etichetta verificata", reserved=True, category_id=category["id"])
        stock_codes.save(barcode, data)
        if quantity:
            create_article_batch(barcode, quantity, data.get("quantity_date", ""), serials, batch_code=lot, location_id=location_id, purchase_url=data.get("purchase_url",""))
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
        return jsonify({"status": "error", "error": tr("Codice/SKU e nome articolo sono obbligatori.")}), 400
    location_id = _selected_location(payload)
    quantity = _quantity(payload.get("quantity", 0))
    if not quantity and (location_id or payload.get("purchase_url") or (payload.get("serial_numbers") or "").strip()):
        return jsonify(error=tr("Indica la quantità per salvare ubicazione e seriali.")), 400
    reuse = warehouse_catalog.decide(barcode)
    shared_url = profiles.web_link(payload.get("shared_url"))
    shared = {}
    if shared_url:
        if db_get_article(barcode):
            return jsonify(error=tr("Codice già presente. La scheda è stata conservata.")),409
        shared = {"url":shared_url, "final":profiles.web_link(payload.get("final_url")),
                  "code":payload.get("barcode","").strip()[:140], "photos":[]}
        for key in ("ids","offer"):
            try:
                fields = json.loads(payload.get("shared_"+key,"{}"))
                if not isinstance(fields,dict) or len(fields)>20:
                    raise ValueError
                shared[key] = {k[:60]:str(v)[:256] for k,v in fields.items()}
            except (TypeError,ValueError,RecursionError):
                abort(400)
        shared["observed"] = str(payload.get("observed",""))[:32]
    image_url = (payload.get("image_url") or "").strip()
    image_file = request.files.get("image_file")
    if reuse:
        image_url, image_file, name = "", None, reuse["name"]
    try:
        if image_file and image_file.filename:
            image_url = _save_article_image_file(image_file, name)
        elif image_url:
            if amazon_share.media_url(image_url):
                _, mime, body = company_web.fetch(image_url,_PRODUCER_LOGO_MAX_BYTES,allow=amazon_share.media_url)
                image_url = _store_article_image_bytes(body,name,_PRODUCER_LOGO_ALLOWED_TYPES.get(mime,""))
            else:
                image_url = _localize_article_image(image_url, name)
    except Exception as exc:
        return jsonify({"status": "error", "error": tr('Immagine articolo non copiata localmente: {}', exc)}), 400
    if shared:
        from concurrent.futures import ThreadPoolExecutor
        urls = [] if reuse else list(dict.fromkeys(request.form.getlist("shared_image")))[:5]
        with ThreadPoolExecutor(max_workers=5) as pool:
            for image in pool.map(shared_products.photo,urls):
                if image:
                    shared["photos"].append(_store_article_image_bytes(image,name,".jpg"))
        unavailable = len(urls) - len(shared["photos"])
        if not image_url and shared["photos"]:
            image_url = shared["photos"].pop(0)
        if unavailable:
            flash(tr("Alcune immagini della pagina non erano più disponibili."), "error")
    article = Article(
        barcode=barcode,
        name=name,
        brand=(payload.get("brand") or "").strip(),
        category="",
        provenance=(payload.get("provenance") or "Inserimento manuale").strip(),
        price=(payload.get("price") or "").strip(),
        currency=(payload.get("currency") or "EUR").strip() or "EUR",
        description=(payload.get("description") or "").strip(),
        image_url=image_url,
        brand_image_url=(payload.get("brand_image_url") or "").strip(),
    )
    if reuse:
        article = replace(article, brand=reuse["brand"], brand_image_url="")
    brand_url = "" if reuse else profiles.web_link(payload.get("brand_url") or payload.get("website_url"))
    try:
        brand_logo = _localize_producer_logo(article.brand_image_url, article.brand) if article.brand else ""
    except company_web.ERRORS:
        return jsonify(error=tr("Logo non disponibile. Rimuovi l’URL del logo e riprova.")),400
    with transaction():
        if location_id and not locations.get(location_id,lock=True):
            abort(409)
        rows = stock_codes.matches(payload.get("barcode") or barcode, barcode, lots=False)
        if len(rows) > 1:
            return _choices(rows)
        if rows:
            return jsonify(error=tr("Codice già associato a una scheda. Scegli un altro codice principale."),
                           barcode=rows[0]["barcode"]), 409
        warehouse_catalog.lock_code(barcode)
        inserted = fetchone("INSERT INTO articles (warehouse_id, barcode,name) VALUES (:active_wh, :code,:name) "
                            "ON CONFLICT(warehouse_id,barcode) DO NOTHING RETURNING barcode",dict(code=barcode,name=name))
        if not inserted:
            return jsonify(error=tr("Codice già presente. La scheda è stata conservata.")),409
        existing = (get_brand(article.brand) or {}) if article.brand else {}
        category = _initial_category(payload)
        article = replace(article,category=category["name"],brand_image_url=existing.get("logo_url") or brand_logo)
        upsert_article(article, reserved=True, source="Link condiviso" if shared else "Inserimento manuale", raw_payload={"manual": True}, quantity=0, category_id=category["id"])
        stock_codes.save(barcode, payload)
        if shared:
            db.execute("UPDATE articles SET shared_data=:data WHERE warehouse_id=:active_wh AND barcode=:barcode",
                       {"data":json.dumps(shared,ensure_ascii=False),"barcode":barcode})
        if article.brand and (brand_url or brand_logo):
            upsert_brand(article.brand,website_url=existing.get("website_url") or brand_url,
                         logo_url=article.brand_image_url, source_url=existing.get("source_url") or brand_url,
                         raw_payload=existing.get("raw_payload") or {"source":"manual_article_form"})
        if quantity:
            create_article_batch(article.barcode, quantity, (payload.get("quantity_date") or "").strip(),
                                 (payload.get("serial_numbers") or "").strip(), "Batch iniziale da inserimento manuale",
                                 (payload.get("batch_code") or "").strip(), (payload.get("purchase_unit_price") or "").strip(),
                                 location_id=location_id,purchase_currency=article.currency,purchase_url=payload.get("purchase_url",""))
        saved = db_get_article(article.barcode)
        _audit("article_manual_create", article.barcode, article.name)
    return jsonify({"status": "ok", "article": saved})


@bp.get("/admin/import/inventree")
@login_required
@require_admin
def import_inventree_page():
    if not _is_plugin_enabled("inventree", "import"):
        flash(tr("Plugin InvenTree non abilitato. Un amministratore può abilitarlo da Admin → Provider lookup."), "error")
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
        return jsonify(error=tr("Modalità di importazione non valida.")), 400
    if full and not preview and not payload.get("revision"):
        return jsonify(error=tr("Conferma l’anteprima prima di importare le giacenze.")), 409
    try:
        plan = plugin_manager.import_items("inventree", base_url=base_url, token=token, plan=True, full=full,
                                           stock=str(payload.get("stock", "1")) == "1",
                                           photos=str(payload.get("photos", "1")) == "1")
        if preview:
            with transaction(snapshot=True):
                _, summary = inventree_inventory.prepare(plan, mode)
            return jsonify(status="ok", preview=True, **summary)
        result = inventree_inventory.apply_inventory(plan, mode, token, payload.get("revision"),
                                                     _article_image_upload_dir(), _article_image_public_url, _audit,
                                                     _producer_logo_upload_dir(), _producer_logo_public_url)
        return jsonify(status="ok", **result)
    except inventree_inventory.Changed:
        return jsonify(error=tr("Dati o giacenze cambiati. Genera una nuova anteprima.")), 409
    except requests.RequestException:
        return jsonify(error=tr("Connessione a InvenTree non riuscita.")), 502
    except ValueError as exc:
        return jsonify({"status": "error", "error": str(exc)}), 400
    except OSError:
        return jsonify(error=tr("Impossibile salvare le foto. Controlla spazio e permessi sul volume upload.")), 500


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
    articles = list(articles)
    warehouse_catalog.review_import(a.barcode for a in articles)
    for article in articles:
        if ((article.image_url.startswith("/uploads/") and not _has_photo(article.image_url))
                or (article.brand_image_url.startswith("/uploads/") and not _has_logo(article.brand_image_url))):
            abort(400)
    count = import_articles(articles, source="CSV/InvenTree")
    _audit("csv_import",str(count))
    return jsonify({"status": "ok", "imported": count})


@bp.post("/admin/plugins/updates")
@login_required
@require_admin
def plugin_updates():
    result = jsonify(updates=registry.updates())
    result.headers["Cache-Control"] = "private, no-store"
    return result


@bp.route("/admin/plugins", methods=["GET","POST"])
@login_required
@require_admin
def admin_plugins():
    from .plugins import languages
    builtins = {p["name"]:p for p in plugin_manager.list_plugins()}
    op, key = request.form.get("op"),request.form.get("key","")
    if request.method == "POST":
        try:
            if key.startswith("work."):
                from .plugins.workshop.store import change
                change(key[5:],op,request.form.get("confirm"))
                _audit("work_module_"+op,key)
                flash(tr("Stato plugin aggiornato."),"ok")
            elif key.startswith(languages.PREFIX):
                languages.change(key, op, request.form.get("default"))
                _audit("language_"+op, key, request.form.get("default", ""))
                flash(tr("Impostazioni delle lingue aggiornate."), "ok")
            elif op == "refresh":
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
                    if op == "update" and key not in builtins:
                        live = registry.installed().get(key)
                        if not live or live["entry"]["version"] != request.form.get("from_version", live["entry"]["version"]):
                            abort(409)
                    if key in builtins:
                        if builtins[key]["enabled"] or op=="enable":
                            from .plugins.workshop.store import put
                            put("activation", key, True)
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
                flash(tr("Stato plugin aggiornato."), "ok")
        except (ValueError,OSError,TypeError,RecursionError):
            _audit("plugin_rejected")
            flash(tr("Pacchetto non disponibile, incompatibile o non valido. Stato precedente conservato."),"error")
        return redirect(url_for("store_organizer.admin_plugins"))
    catalog,status = registry.catalog()
    installed = registry.installed()
    for key,obj in installed.items():
        catalog.setdefault(key,obj["entry"])
    return render_template("admin_plugins.html", plugins=list(builtins.values()), installed=installed,
                           catalog=catalog,status=status,registry=registry,version=APP_VERSION,
                           language_plugins=languages.plugins(), language_states=languages.settings().states)


def _read_doc(slug: str) -> tuple[str, str]:
    from pathlib import Path
    allowed = {"brochure":"docs/brochure.md", "user_guide": "docs/user_guide.md", "admin_guide": "docs/admin_guide.md", "agid_production_guide": "docs/agid_production_guide.md"}
    if slug not in allowed:
        raise FileNotFoundError(slug)
    project_root = Path(__file__).resolve().parents[1]
    path = project_root / allowed[slug]
    return path.stem, path.read_text(encoding="utf-8")


def _markdown_to_html(text: str, highlight: str = "") -> str:
    """Render the local manual subset. Highlight text only, never generated tags."""
    import html
    import re

    pattern = re.compile(re.escape(highlight), re.I) if highlight else None

    def plain(s):
        if not pattern:
            return html.escape(s)
        chunks, start = [], 0
        for match in pattern.finditer(s):
            chunks.extend([html.escape(s[start:match.start()]), "<mark>",
                           html.escape(match.group()), "</mark>"])
            start = match.end()
        chunks.append(html.escape(s[start:]))
        return "".join(chunks)

    def inline(s):
        out = []
        for piece in re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", s):
            if piece.startswith("**") and piece.endswith("**") and len(piece) > 4:
                out.append("<strong>" + plain(piece[2:-2]) + "</strong>")
            elif piece.startswith("`") and piece.endswith("`") and len(piece) > 2:
                out.append("<code>" + plain(piece[1:-1]) + "</code>")
            else:
                out.append(plain(piece))
        return "".join(out)

    chapters = {s[3:]: "cap-" + s[3:5] for s in text.splitlines() if re.match(r"^## [0-9]{2} · ", s)}
    parts = []
    in_list = in_code = False
    for line in text.splitlines():
        raw = line.rstrip()
        if not raw.startswith("- ") and in_list:
            parts.append("</ul>")
            in_list = False
        if raw.startswith("```"):
            parts.append("</code></pre>" if in_code else "<pre><code>")
            in_code = not in_code
        elif in_code:
            parts.append(plain(raw))
        elif raw.startswith("# "):
            parts.append(f"<h1>{inline(raw[2:])}</h1>")
        elif raw.startswith("## "):
            title = raw[3:]
            anchor = f' id="{chapters[title]}"' if title in chapters else ""
            parts.append(f"<h2{anchor}>{inline(title)}</h2>")
        elif raw.startswith("- "):
            if not in_list:
                parts.append("<ul>")
                in_list = True
            title = raw[2:]
            item = inline(title)
            if title in chapters:
                item = f'<a href="#{chapters[title]}">{item}</a>'
            parts.append(f"<li>{item}</li>")
        elif raw:
            parts.append(f"<p>{inline(raw)}</p>")
    if in_list:
        parts.append("</ul>")
    if in_code:
        parts.append("</code></pre>")
    return "\n".join(parts)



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
        return jsonify({"error": tr("PDF non disponibile")}), 404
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
        return "Backup interrotto. Verifica spazio, foto, documenti e modelli locali.", 409
    _audit("backup_full", "application")
    filename = f"store-organizer-backup-{APP_VERSION}-{APP_BUILD}.zip"
    return send_file(backup, as_attachment=True, download_name=filename, mimetype="application/zip")

@bp.post("/batches/<int:batch_id>/transfer")
@login_required
@require_writer
def batch_transfer(batch_id):
    destination = _selected_location(request.form)
    amount = _quantity(request.form.get("quantity"))
    expected = _quantity(request.form.get("available"))
    source = request.form.get("origin", "")
    try:
        with transaction():
            scan = request.form.get("destination_code", "").strip()
            if scan and locations.destination(scan, source)["uid"] != destination:
                raise ValueError(tr("La destinazione è cambiata. Ripeti la scansione."))
            target = db.transfer_batch(batch_id, destination, amount, expected, source,
                                       request.form.getlist("serial"))
            _audit("batch_transfer", str(batch_id),
                   f"{source or '-'} -> {destination}, qty={amount}, lot={target}")
    except LookupError:
        abort(409, description=tr("Il lotto è cambiato. Ricarica la scheda prima di trasferire."))
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for(".batch_detail", batch_id=batch_id, _anchor="transfer"))
    flash(tr('Trasferite {} unità nel lotto #{}. Totale articolo invariato.', amount, target), "ok")
    return redirect(url_for(".batch_detail", batch_id=target))


@bp.get("/reader")
@login_required
def code_reader():
    providers = market_scan.active(plugin_manager) if current_user.can_write else {}
    shops = {key:shop.name for key,shop in SHOPS.items() if key in providers}
    return render_template("reader.html", shops=shops, amazon=bool(providers.keys()-shops.keys()))


def _local_scan(code, mode):
    """Resolve labels locally, even if an old label contains a previous host name."""
    article = re.fullmatch(r"SOA:([^:]{1,256})", code, re.I)
    if article and article[1].isalnum():
        key = db.resolve_article_code(article[1])
        if db_get_article(key):
            return jsonify(target=url_for(".article_detail", barcode=key))
        return jsonify(error=tr("Articolo inesistente o eliminato.")), 404
    compact = re.fullmatch(r"SOL:([0-9]{1,39})", code, re.I)
    if compact:
        if int(compact[1]) >= 2**128:
            return jsonify(error=tr("Identificativo ubicazione non valido.")), 400
        code = f"STORE-ORGANIZER-LOCATION:{int(compact[1]):032x}"
    batch = re.fullmatch(r"(?:SOB|STORE-ORGANIZER-BATCH):(\d{1,18})", code, re.I)
    place = re.fullmatch(r"(?:https?://[^/?#]+)?(?:/[^/?#]+)*/locations/([0-9a-f]{32})/?", code, re.I)
    if not place:
        place = re.fullmatch(r"STORE-ORGANIZER-LOCATION:([0-9a-f]{32})", code, re.I)
    if batch or (mode == "batch" and re.fullmatch(r"\d{1,18}", code)):
        bid = int(batch[1] if batch else code)
        if get_article_batch(bid):
            return jsonify(target=url_for(".batch_detail", batch_id=bid))
        return jsonify(error=tr("Lotto inesistente o eliminato.")), 404
    if place:
        uid = place[1].lower()
        if locations.get(uid):
            return jsonify(target=url_for(".location_detail", uid=uid))
        return jsonify(error=tr("Ubicazione inesistente o eliminata.")), 404
    if mode != "batch":
        # Treat historical QR contents strictly as local lookup keys. Never open
        # or fetch their original URLs. Numeric IDs alone need explicit place mode.
        old = re.fullmatch(r"(?:https?://[^/?#]+)?(?:/[^/?#]+)*/locations/([0-9]{1,10})/?", code, re.I)
        number = old[1] if old else (code if mode == "place" and code.isdecimal() else None)
        matches = fetchall("""SELECT uid FROM (SELECT * FROM locations WHERE warehouse_id=:active_wh) locations WHERE legacy_qr=:code
                           OR legacy_id=:number LIMIT 2""", {"code":code, "number":number})
        if len(matches) > 1:
            return jsonify(error=tr("QR storico ambiguo. Leggi il nuovo QR dell’ubicazione.")), 409
        if matches:
            if mode != "place" and stock_codes.matches(code):
                return jsonify(error=tr("Codice condiviso. Seleziona Ubicazione o cerca l’articolo.")), 409
            return jsonify(target=url_for(".location_detail", uid=matches[0]["uid"]))
        if old:
            return jsonify(error=tr("Ubicazione inesistente o eliminata.")), 404
    if mode == "batch":
        matches = fetchall("SELECT id FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches WHERE batch_code=:code LIMIT 2", {"code":code})
        if len(matches) == 1:
            return jsonify(target=url_for(".batch_detail", batch_id=matches[0]["id"]))
        return jsonify(error=tr("Tag assente o ambiguo. Leggi il QR del lotto.")), 404
    if mode == "place":
        key = code
        matches = fetchall("""SELECT uid FROM (SELECT * FROM locations WHERE warehouse_id=:active_wh) locations WHERE uid=:key OR lower(label)=lower(:key)
                           OR lower(name)=lower(:key) LIMIT 2""", {"key":key})
        if len(matches) == 1:
            return jsonify(target=url_for(".location_detail", uid=matches[0]["uid"]))
        return jsonify(error=tr("Ubicazione assente o ambigua. Leggi il QR o il percorso completo.")), 404
    return None


@bp.post("/api/reader")
@login_required
def read_code():
    mode = request.form.get("mode", "local")
    market = mode=="amazon" or mode in SHOPS
    if not market and mode not in ("local","intake","place","batch","destination","dispatch"):
        abort(400)
    if (market or mode in ("intake","destination","dispatch")) and not current_user.can_write:
        abort(403)
    if market:
        providers = market_scan.active(plugin_manager)
        if not (providers.keys() - SHOPS.keys() if mode=="amazon" else mode in providers):
            abort(403)
    if "photo" in request.files:
        try:
            choices, review = labels.reader_scan(request.files["photo"])
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
        if not choices:
            return jsonify(error=tr("Nessun simbolo leggibile. Avvicina il codice o scegli un’altra foto.")), 404
        # Decoding alone does not call a provider. The chosen reader mode handles the value.
        return jsonify(choices=choices, **({"review": True} if review else {}))
    code = request.form.get("code","").strip()
    if not code or len(code) > 4096 or "\0" in code:
        abort(400)
    if mode == "dispatch":
        with transaction(snapshot=True):
            return _dispatch_choices(code)
    if mode == "destination":
        try:
            place = locations.destination(code, request.form.get("origin", ""))
        except ValueError as exc:
            return jsonify(error=str(exc)), 409
        return jsonify(uid=place["uid"], label=place["label"])
    target = _local_scan(code, mode)
    if target is not None:
        return target
    parsed = parse_code_payload(code)
    # A manufacturer PN may contain a complete GTIN as just one segment.
    exact_pn = market and market_scan.is_part_number(code)
    rows = stock_codes.matches(code, "" if exact_pn else parsed["value"])
    if len(rows) > 1:
        return _choices(rows)
    if rows:
        return jsonify(target=url_for(".article_detail", barcode=rows[0]["barcode"]))
    if market:
        shared = _reuse_lookup(code if exact_pn else parsed["value"])
        if shared:
            return jsonify(target=url_for(".article_detail", barcode=shared["barcode"]), created=True)
        return _market_import(code, mode, providers)
    if parsed["type"] == "qr_url" or (parsed["type"] == "qr_text" and
            (len(code)>180 or "://" in code or not normalize_barcode(code))):
        return jsonify(error=tr("QR non riconosciuto. Per una pagina prodotto usa Nuovo articolo.")), 400
    value = parsed["value"]
    key = db.resolve_article_code(value)
    if fetchone("SELECT barcode FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) articles WHERE barcode=:key", {"key":key}):
        return jsonify(target=url_for(".article_detail", barcode=key))
    if mode == "intake":
        return get_article(code)
    return jsonify(error=tr("Codice assente in archivio."), search=url_for(".index", q=value)), 404


def _dispatch_choices(code):
    """Scan only. Never call a provider or change stock while picking items."""
    lot = re.fullmatch(r"(?:SOB|STORE-ORGANIZER-BATCH):([0-9]{1,18})", code, re.I)
    article = re.fullmatch(r"SOA:([^:]{1,256})", code, re.I)
    if lot:
        batch = get_article_batch(int(lot[1]))
        lots = [batch] if batch else []
    elif article:
        lots = db.list_article_batches(db.resolve_article_code(article[1]))
    else:
        owners = stock_codes.matches(code, parse_code_payload(code)["value"])
        lots = []
        for owner in owners:
            for batch in db.list_article_batches(owner["barcode"]):
                numbers = stock_codes.lines(batch["serial_numbers"])
                if (set(owner["fields"]) <= {"Lotto", "Seriale"} and
                        code.casefold() not in {v.casefold() for v in [batch["batch_code"] or "", *numbers]}):
                    continue
                lots.append(batch)
    choices = []
    names = {}
    for batch in lots:
        if batch["quantity"] <= 0:
            continue
        key = batch["article_barcode"]
        numbers = stock_codes.lines(batch["serial_numbers"])
        if key not in names:
            names[key] = fetchone("SELECT name FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) articles WHERE barcode=:key", dict(key=key))["name"]
        choices.append(dict(id=batch["id"], barcode=key, name=names[key],
                            tag=batch["batch_code"], location=batch["location"], quantity=batch["quantity"],
                            serials=numbers, revision=_batch_revision(batch),
                            scanned=next((v for v in numbers if v.casefold()==code.casefold()), "")))
    if not choices:
        return jsonify(error=tr("Nessuna giacenza disponibile per questo codice.")), 404
    return jsonify(dispatch=choices)


@bp.post("/api/reader/dispatch")
@login_required
@require_writer
def dispatch():
    body = request.get_json()
    if not isinstance(body, dict) or body.get("confirm") is not True:
        return jsonify(error=tr("Conferma lo scarico delle unità selezionate.")), 400
    items = body.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= 200:
        abort(400)
    seen = set()
    for entry in items:
        if (not isinstance(entry, dict) or type(entry.get("id")) is not int or
                not 0 < entry["id"] <= 2**31-1 or entry["id"] in seen or
                not isinstance(entry.get("barcode"), str) or not entry["barcode"] or
                not isinstance(entry.get("revision"), str) or
                type(entry.get("loose")) is not int or entry["loose"] < 0 or
                not isinstance(entry.get("serials"), list)):
            abort(400)
        seen.add(entry["id"])
    total = 0
    with transaction():
        # Lock articles in a consistent order, revalidating each reviewed lot.
        for entry in sorted(items, key=lambda x: (x["barcode"], x["id"])):
            bid, key = entry["id"], entry["barcode"]
            db._lock_stock(key)
            batch = get_article_batch(bid)
            if not batch or batch["article_barcode"] != key:
                raise stock_codes.Conflict(tr("Il lotto è cambiato. Ricontrolla quantità e seriali."))
            state = _expected(batch, entry)
            numbers = stock_codes.lines(batch["serial_numbers"])
            amount = entry["loose"] + len(entry["serials"])
            if not 0 < amount <= batch["quantity"] or entry["loose"] > batch["quantity"] - len(numbers):
                raise stock_codes.Conflict(tr("Controlla la quantità e seleziona i seriali da scaricare."))
            update_article_batch(bid, batch["quantity"]-amount, batch["batch_date"], notes=batch["notes"],
                                 removed_serials=entry["serials"], expected=state)
            _audit("reader_dispatch", str(bid), f"qty={amount}, serials={len(entry['serials'])}")
            total += amount
    return jsonify(total=total, message=tr("Scarico registrato. Unità in uscita: {}", total))


def _market_import(code, mode, providers):
    try:
        parsed = market_scan.identifier(code, mode)
    except ValueError:
        return jsonify(error=tr("Usa un PN di 3–80 caratteri con almeno una cifra e senza spazi, oppure un EAN, UPC o GTIN valido. Amazon accetta anche ASIN.")), 400
    url = market_scan.search_url(mode,parsed)
    public = mode!="amazon" or "amazon_it" in providers
    pn = parsed["value"] if parsed["type"] == "pn" else ""
    if pn and not public:
        return jsonify(error=tr("Per cercare un PN su Amazon.it abilita il plugin amazon_it.")), 400
    link = request.form.get("product_link","").strip()
    confirmed = bool(link and request.form.get("confirm_product")==code)
    auth = market_api.credentials(mode, providers) if pn else {}
    if "api_proof" in request.form:
        item = market_api.confirm(mode, pn, link, request.form["api_proof"]) if confirmed and auth else None
        if not item:
            return jsonify(error=tr("Proposta non valida o scaduta. Ripeti la ricerca.")), 400
    else:
        if auth and not link:
            products = market_api.preview(mode, pn, auth)
            if products:
                return jsonify(market_url=url, public=public, products=products,
                               error=tr("Risultati API. Verifica modello e confezione prima di confermare."))
        try:
            item, choices = market_scan.lookup(providers,mode,parsed,link,confirmed)
        except (*company_web.ERRORS, TypeError, AttributeError):
            item, choices = None, {}
    if not item:
        if choices is None:
            error = tr("Il codice della scheda non coincide. Nessun articolo creato.")
        elif choices:
            error = tr("Controlla la corrispondenza e conferma il prodotto.")
        else:
            error = tr("Scheda non verificabile. Apri la ricerca e controlla il prodotto.")
        if auth and not link:
            error = tr("Nessuna proposta API. Ricerca pubblica.") + " " + error
        return jsonify(market_url=url, public=public, error=error,
                       products=[dict(url=k,name=v) for k,v in (choices or {}).items()])
    key = item["barcode"]
    gtin = parsed["value"] if parsed["type"]=="barcode" else item["ids"].get("GTIN","")
    reuse = warehouse_catalog.decide(key)
    canonical = item["final_url"]
    try:
        picture = None if reuse else market_scan.image(mode,item)
    except company_web.ERRORS:
        picture = None
    with transaction():
        maintenance.lock()
        rows = stock_codes.matches(key,gtin)
        if pn:
            # Recheck the PN under the write lock. Another scan may have finished first.
            owners = {r["barcode"]:r for r in rows}
            for row in stock_codes.matches(pn):
                owners.setdefault(row["barcode"], row)
            rows = list(owners.values())
        if len(rows)>1:
            return _choices(rows)
        if rows:
            return jsonify(target=url_for(".article_detail", barcode=rows[0]["barcode"]))
        warehouse_catalog.lock_code(key)
        inserted = fetchone("INSERT INTO articles (warehouse_id, barcode,name) VALUES (:active_wh, :code,:name) "
                            "ON CONFLICT(warehouse_id,barcode) DO NOTHING RETURNING barcode",
                            dict(code=key,name=item["name"]))
        if not inserted:
            return jsonify(target=url_for(".article_detail", barcode=key))
        image = ""
        if picture:
            try:
                image = _store_article_image_bytes(picture,key,".jpg")
            except (OSError,ValueError):
                image = ""
        article = Article(key,item["name"],brand=item["brand"],description=item["description"],
                          provenance=item["source"],price=item.get("price",""),
                          currency=item.get("currency") or "EUR",image_url=image)
        upsert_article(article,reserved=True,source=item["source"],quantity=0,category_id=db.ensure_default_category(),
                       raw_payload={"search_url":canonical})
        ids = item["ids"]
        if gtin or pn:
            stock_codes.save(key, {"item_barcode":gtin, "pn_barcode":pn})
        if gtin:
            ids["GTIN"] = gtin
        shared = dict(url=canonical,final=canonical,code=key,ids=ids,offer=item["offer"],
                      observed=item["observed"],photos=[])
        db.execute("UPDATE articles SET shared_data=:data WHERE warehouse_id=:active_wh AND barcode=:barcode",
                   {"data":json.dumps(shared,ensure_ascii=False),"barcode":key})
        _audit("reader_import",key,item["source"])
    return jsonify(target=url_for(".article_detail", barcode=key), created=True)


@bp.post("/api/batches/purchase-urls")
@login_required
@require_writer
def purchase_urls():
    term = request.form.get("q","").strip().lower()
    if not term or len(term)>2048:
        return jsonify(urls=[])
    term = term.replace("!","!!").replace("%","!%").replace("_","!_")
    rows = fetchall("""SELECT purchase_url FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches
        WHERE purchase_url<>'' AND lower(purchase_url) LIKE :term ESCAPE '!' AND id<>:exclude
        GROUP BY purchase_url ORDER BY count(*) DESC,max(id) DESC LIMIT 8""",
        dict(term="%"+term+"%",exclude=_quantity(request.form.get("exclude") or 0)))
    return jsonify(urls=[r["purchase_url"] for r in rows if profiles.web_link(r["purchase_url"])])
