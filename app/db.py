from __future__ import annotations

import json
import os
import unicodedata
from dataclasses import asdict
from pathlib import Path
from typing import Iterable, Optional

from werkzeug.security import generate_password_hash

from . import location_upgrade, locations, profiles, stock_codes
from .catalog import Article, normalize_barcode
from .database import database_backend, execute, fetchall, fetchone, transaction
from .i18n import tr


def _bool(value: bool) -> int:
    return 1 if value else 0


@transaction()
def init_db() -> None:
    if database_backend() == "postgresql":
        # Serialise schema bootstrap across Gunicorn workers.
        execute("SELECT pg_advisory_xact_lock(1483310961)")
    numeric_key, legacy_directory = create_schema()
    if not _migration_applied("0.1.15-001"):
        _mark_migration("0.1.15-001", "Optional workshop plugin data")
    _seed_default_configs()
    _seed_initial_admin()
    from .warehouse_schema import bootstrap
    bootstrap()
    if not _migration_applied("0.1.22-001"):
        _mark_migration("0.1.22-001", "Warehouses, explicit access and shared catalogue cards")
    _apply_migrations()
    pending_locations = not _migration_applied("0.1.5-001")
    if legacy_directory:
        location_upgrade.import_directory()
    if numeric_key or legacy_directory or pending_locations:
        locations.migrate()
    if numeric_key:
        _mark_migration("0.1.8-001", "Retain numeric batch location keys and link named shelves by UID")
    if legacy_directory:
        _mark_migration("0.1.9-001", "Upgrade legacy location directories and link batches to stable UIDs")
    if pending_locations:
        _mark_migration("0.1.5-001", "Shared stock locations and manufacturer profiles")
    if not _migration_applied("0.1.10-001"):
        # A previous import may have cached an empty path or just an identifier.
        execute("""UPDATE article_batches SET location=(SELECT label FROM (SELECT * FROM locations WHERE warehouse_id=:active_wh) locations
                   WHERE uid=article_batches.location_id)
                   WHERE warehouse_id=:active_wh AND EXISTS (SELECT 1 FROM (SELECT * FROM locations WHERE warehouse_id=:active_wh) locations WHERE uid=article_batches.location_id
                   AND label<>coalesce(article_batches.location,''))""")
        _mark_migration("0.1.10-001", "Optional item and part number barcodes")
    if not _migration_applied("0.1.12-001"):
        _mark_migration("0.1.12-001", "Optional purchase documentation URL per batch")
    if not _migration_applied("0.1.11-001"):
        _mark_migration("0.1.11-001", "Scope category names to their parent")
    _backfill_categories_from_legacy_field()
    if not _migration_applied("0.1.3-002"):
        execute("""UPDATE batch_documents SET
            article_barcode=(SELECT b.article_barcode FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) b WHERE b.id=batch_documents.batch_id),
            article_name=(SELECT a.name FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) b JOIN (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) a ON a.barcode=b.article_barcode WHERE b.id=batch_documents.batch_id),
            batch_label=(SELECT b.batch_code FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) b WHERE b.id=batch_documents.batch_id)
            WHERE warehouse_id=:active_wh AND article_barcode=''""")
        for item in fetchall("SELECT barcode FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) articles"):
            record_stock(item["barcode"], "apertura")
        _mark_migration("0.1.3-002", "Independent batch archive and dated inventory observations")


def record_stock(barcode, reason):
    """Observe the balance and latest priced lot (date then ID) or catalogue price."""
    execute("""INSERT INTO inventory_history (warehouse_id, barcode,name,brand,quantity,price,currency,reason)
        SELECT :active_wh,a.barcode,a.name,a.brand,a.quantity,COALESCE(b.purchase_unit_price,a.price),
               COALESCE(NULLIF(b.purchase_currency,''),NULLIF(a.currency,''),'EUR'),:reason
        FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) a LEFT JOIN (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) b ON b.id=(
            SELECT id FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches WHERE article_barcode=a.barcode AND purchase_unit_price<>''
            ORDER BY COALESCE(NULLIF(batch_date,''),substr(CAST(created_at AS TEXT),1,10)) DESC,id DESC LIMIT 1)
        WHERE a.barcode=:code""", {"code":normalize_barcode(barcode), "reason":reason})


def create_schema() -> tuple[bool, bool]:
    """Report preserved numeric keys and legacy directories requiring migration."""
    from .plugins.workshop import store
    store.schema()
    execute(
        """
        CREATE TABLE IF NOT EXISTS articles (
            barcode TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            brand TEXT DEFAULT '',
            category TEXT DEFAULT '',
            provenance TEXT DEFAULT '',
            quantity INTEGER DEFAULT 0,
            quantity_date TEXT DEFAULT '',
            price TEXT DEFAULT '',
            currency TEXT DEFAULT 'EUR',
            description TEXT DEFAULT '',
            image_url TEXT DEFAULT '',
            brand_image_url TEXT DEFAULT '',
            source TEXT DEFAULT 'local',
            raw_payload TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    category_id_sql = "INTEGER PRIMARY KEY AUTOINCREMENT" if database_backend() == "sqlite" else "INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY"
    execute(
        f"""
        CREATE TABLE IF NOT EXISTS categories (
            id {category_id_sql},
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            color TEXT DEFAULT '',
            parent_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    execute(
        """
        CREATE TABLE IF NOT EXISTS brands (
            name TEXT PRIMARY KEY,
            website_url TEXT DEFAULT '',
            logo_url TEXT DEFAULT '',
            source_url TEXT DEFAULT '',
            raw_payload TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    execute(
        """
        CREATE TABLE IF NOT EXISTS article_categories (
            article_barcode TEXT NOT NULL,
            category_id INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(article_barcode, category_id)
        )
        """
    )
    batch_id_sql = "INTEGER PRIMARY KEY AUTOINCREMENT" if database_backend() == "sqlite" else "INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY"
    execute(
        f"""
        CREATE TABLE IF NOT EXISTS article_batches (
            id {batch_id_sql},
            article_barcode TEXT NOT NULL,
            batch_date TEXT DEFAULT '',
            batch_code TEXT DEFAULT '',
            quantity INTEGER DEFAULT 0,
            purchase_unit_price TEXT DEFAULT '',
            serial_numbers TEXT DEFAULT '',
            notes TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    doc_id_sql = "INTEGER PRIMARY KEY AUTOINCREMENT" if database_backend() == "sqlite" else "INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY"
    execute(
        f"""
        CREATE TABLE IF NOT EXISTS batch_documents (
            id {doc_id_sql},
            batch_id INTEGER NOT NULL,
            original_filename TEXT NOT NULL,
            stored_filename TEXT NOT NULL,
            content_type TEXT DEFAULT '',
            size_bytes INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    user_id_sql = "INTEGER PRIMARY KEY AUTOINCREMENT" if database_backend() == "sqlite" else "INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY"
    execute(
        f"""
        CREATE TABLE IF NOT EXISTS users (
            id {user_id_sql},
            username TEXT UNIQUE NOT NULL,
            display_name TEXT DEFAULT '',
            email TEXT DEFAULT '',
            password_hash TEXT DEFAULT '',
            auth_type TEXT NOT NULL DEFAULT 'local',
            external_id TEXT DEFAULT '',
            is_admin INTEGER DEFAULT 0,
            role TEXT DEFAULT 'reader',
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    execute("""
        CREATE TABLE IF NOT EXISTS device_logins (
            uid TEXT PRIMARY KEY, user_id INTEGER NOT NULL, verifier TEXT UNIQUE NOT NULL,
            label TEXT NOT NULL, created BIGINT NOT NULL, expires BIGINT NOT NULL
        )
    """)
    execute(
        """
        CREATE TABLE IF NOT EXISTS app_config (
            key TEXT PRIMARY KEY,
            value TEXT DEFAULT '',
            section TEXT DEFAULT 'general',
            is_secret INTEGER DEFAULT 0,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    execute(
        """
        CREATE TABLE IF NOT EXISTS app_schema_migrations (
            version TEXT PRIMARY KEY,
            description TEXT DEFAULT '',
            applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    audit_id_sql = "INTEGER PRIMARY KEY AUTOINCREMENT" if database_backend() == "sqlite" else "INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY"
    execute(
        f"""
        CREATE TABLE IF NOT EXISTS audit_log (
            id {audit_id_sql},
            actor TEXT DEFAULT '',
            action TEXT NOT NULL,
            target TEXT DEFAULT '',
            details TEXT DEFAULT '',
            ip_address TEXT DEFAULT '',
            user_agent TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    execute(f"""CREATE TABLE IF NOT EXISTS inventory_history (
        id {audit_id_sql}, barcode TEXT NOT NULL, name TEXT, brand TEXT,
        quantity INTEGER NOT NULL, price TEXT, currency TEXT, reason TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    execute("CREATE INDEX IF NOT EXISTS history_article ON inventory_history(barcode,id)")
    execute("CREATE INDEX IF NOT EXISTS audit_date ON audit_log(created_at)")
    execute("CREATE INDEX IF NOT EXISTS stock_article ON article_batches(article_barcode,id)")
    execute("CREATE INDEX IF NOT EXISTS docs_batch ON batch_documents(batch_id)")
    legacy_directory = database_backend() == "postgresql" and location_upgrade.preserve_directory()
    execute("""CREATE TABLE IF NOT EXISTS locations (
        uid TEXT PRIMARY KEY, name TEXT NOT NULL, position TEXT NOT NULL, notes TEXT NOT NULL,
        label TEXT NOT NULL, norm TEXT NOT NULL UNIQUE, external_id TEXT UNIQUE)""")
    numeric_key = database_backend() == "postgresql" and locations.preserve_numeric_key()
    _ensure_schema_columns()
    _scope_category_names()
    from .warehouse_schema import schema
    schema()
    store.seed()
    execute("CREATE INDEX IF NOT EXISTS stock_location ON article_batches(location_id)")
    return numeric_key, legacy_directory


def _scope_category_names():
    """Retain IDs, timestamps, memberships and the SQLite allocator on upgrades."""
    if database_backend() == "postgresql":
        execute("ALTER TABLE categories DROP CONSTRAINT IF EXISTS categories_name_key")
    elif any(r["origin"] == "u" and r["unique"] for r in fetchall("PRAGMA index_list(categories)")):
        previous = fetchone("SELECT seq FROM sqlite_sequence WHERE name='categories'")
        execute("""CREATE TABLE categories_scoped (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            description TEXT DEFAULT '', color TEXT DEFAULT '', parent_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        execute("""INSERT INTO categories_scoped
            SELECT id,name,description,color,parent_id,created_at,updated_at FROM categories""")
        execute("DROP TABLE categories")
        execute("ALTER TABLE categories_scoped RENAME TO categories")
        if previous:
            execute("UPDATE sqlite_sequence SET seq=max(seq,:seq) WHERE name='categories'", previous)
    # NULL parents also need a unique sibling set. Retain old case-only variants.
    # The sibling constraint is installed after the warehouse column is present.


def _ensure_schema_columns() -> None:
    for table, names in (("batch_documents", ("kind","retain_until","article_barcode","article_name","batch_label")),
                         ("articles", ("shared_data", "item_barcode", "pn_barcode")),
                         ("brands", ("profile_data",)),
                         ("locations", ("legacy_id", "legacy_qr")),
                         ("article_batches", ("purchase_currency","location_id","offer_data","transfer_path","purchase_url"))):
        sqlite = database_backend() == "sqlite"
        present = {row["name"] for row in fetchall(f"PRAGMA table_info({table})")} if sqlite else set()
        for name in names:
            if name not in present:
                clause = "" if sqlite else "IF NOT EXISTS "
                execute(f"ALTER TABLE {table} ADD COLUMN {clause}{name} TEXT DEFAULT ''")
    execute("CREATE INDEX IF NOT EXISTS docs_expiry ON batch_documents(retain_until)")
    # Portable, defensive migrations for deployments upgraded from earlier 0.1.0 snapshots.
    if database_backend() == "sqlite":
        table_cols = {
            "articles": {row["name"] for row in fetchall("PRAGMA table_info(articles)")},
            "users": {row["name"] for row in fetchall("PRAGMA table_info(users)")},
            "categories": {row["name"] for row in fetchall("PRAGMA table_info(categories)")},
            "article_batches": {row["name"] for row in fetchall("PRAGMA table_info(article_batches)")},
        }
        if "inventree_search" not in table_cols["articles"]:
            execute("ALTER TABLE articles ADD COLUMN inventree_search TEXT DEFAULT ''")
        if "inventree_data" not in table_cols["articles"]:
            execute("ALTER TABLE articles ADD COLUMN inventree_data TEXT DEFAULT ''")
        if "location" not in table_cols["article_batches"]:
            execute("ALTER TABLE article_batches ADD COLUMN location TEXT DEFAULT ''")
        if "provenance" not in table_cols["articles"]:
            execute("ALTER TABLE articles ADD COLUMN provenance TEXT DEFAULT ''")
        if "quantity" not in table_cols["articles"]:
            execute("ALTER TABLE articles ADD COLUMN quantity INTEGER DEFAULT 0")
        if "brand_image_url" not in table_cols["articles"]:
            execute("ALTER TABLE articles ADD COLUMN brand_image_url TEXT DEFAULT ''")
        if "quantity_date" not in table_cols["articles"]:
            execute("ALTER TABLE articles ADD COLUMN quantity_date TEXT DEFAULT ''")
        if "role" not in table_cols["users"]:
            execute("ALTER TABLE users ADD COLUMN role TEXT DEFAULT 'reader'")
        if "parent_id" not in table_cols["categories"]:
            execute("ALTER TABLE categories ADD COLUMN parent_id INTEGER")
        if "batch_code" not in table_cols["article_batches"]:
            execute("ALTER TABLE article_batches ADD COLUMN batch_code TEXT DEFAULT ''")
        if "purchase_unit_price" not in table_cols["article_batches"]:
            execute("ALTER TABLE article_batches ADD COLUMN purchase_unit_price TEXT DEFAULT ''")
    else:
        execute("ALTER TABLE articles ADD COLUMN IF NOT EXISTS inventree_search TEXT DEFAULT ''")
        execute("ALTER TABLE articles ADD COLUMN IF NOT EXISTS inventree_data TEXT DEFAULT ''")
        execute("ALTER TABLE article_batches ADD COLUMN IF NOT EXISTS location TEXT DEFAULT ''")
        execute("ALTER TABLE articles ADD COLUMN IF NOT EXISTS provenance TEXT DEFAULT ''")
        execute("ALTER TABLE articles ADD COLUMN IF NOT EXISTS quantity INTEGER DEFAULT 0")
        execute("ALTER TABLE articles ADD COLUMN IF NOT EXISTS brand_image_url TEXT DEFAULT ''")
        execute("ALTER TABLE articles ADD COLUMN IF NOT EXISTS quantity_date TEXT DEFAULT ''")
        execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS role TEXT DEFAULT 'reader'")
        execute("ALTER TABLE categories ADD COLUMN IF NOT EXISTS parent_id INTEGER")
        execute("ALTER TABLE article_batches ADD COLUMN IF NOT EXISTS batch_code TEXT DEFAULT ''")
        execute("ALTER TABLE article_batches ADD COLUMN IF NOT EXISTS purchase_unit_price TEXT DEFAULT ''")


def _migration_applied(version: str) -> bool:
    return bool(fetchone("SELECT version FROM app_schema_migrations WHERE version = :version", {"version": version}))


def _mark_migration(version: str, description: str) -> None:
    execute(
        """
        INSERT INTO app_schema_migrations (version, description) VALUES (:version, :description)
        ON CONFLICT(version) DO UPDATE SET description=EXCLUDED.description
        """,
        {"version": version, "description": description},
    )


def _apply_migrations() -> None:
    migrations = [
        ("0.1.0-001", "Initial Store Organizer schema"),
        ("0.1.0-002", "Add database backend abstraction and PostgreSQL support"),
        ("0.1.0-003", "Remove Amazon plugin and add free technology lookup providers"),
        ("0.1.0-004", "Add Google Custom Search lookup plugin"),
        ("0.1.0-005", "Add Google free-quota search plugin"),
        ("0.1.0-006", "Add configurable plugin activation and dedicated InvenTree import page"),
        ("0.1.0-008", "Remove Google Custom Search Engine usage and add Google Web Search link plugin"),
        ("0.1.0-009", "Add AGID production hardening controls and audit log"),
        ("0.1.0-010", "Add DuckDuckGo Instant Answer lookup plugin"),
        ("0.1.0-011", "Add category management, multi-category article assignment and article deletion"),
        ("0.1.0-012", "Add Google name-only search, collapsible category groups and quantity filter"),
        ("0.1.0-013", "Add article detail, brand detail and quantity date"),
        ("0.1.0-014", "Add category typeahead assignment and enforce at least one category per article"),
        ("0.1.0-015", "Add paginated inventory view and persistent Docker Compose data volumes"),
        ("0.1.0-016", "Add subcategories, article batches, batch documents, serials and QR batch summary"),
        ("0.1.0-017", "Add brand registry with assisted Google brand confirmation workflow"),
        ("0.1.0-018", "Add optional user batch ID and producer management UI"),
        ("0.1.0-019", "Add optional purchase unit price to article batches"),
        ("0.1.3-001", "Record inventory provenance, part details and stock locations"),
    ]
    for version, description in migrations:
        if not _migration_applied(version):
            _mark_migration(version, description)



def _backfill_categories_from_legacy_field() -> None:
    """Populate category relations and guarantee that every article has one category."""
    default_id = ensure_default_category()
    rows = fetchall("SELECT barcode, category FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) articles")
    for row in rows:
        if get_article_category_ids(row["barcode"]):
            continue
        category_name = str(row.get("category") or "").strip()
        category_id = ensure_category(category_name) if category_name else default_id
        if category_id:
            assign_article_categories(row["barcode"], [category_id])


def _seed_default_configs() -> None:
    defaults = {
        "auth.local.enabled": ("1", "authentication", 0),
        "auth.ldap.enabled": ("0", "authentication", 0),
        "auth.ldap.server_uri": ("", "authentication", 0),
        "auth.ldap.bind_dn": ("", "authentication", 0),
        "auth.ldap.bind_password": ("", "authentication", 1),
        "auth.ldap.user_base_dn": ("", "authentication", 0),
        "auth.ldap.user_filter": ("(uid={username})", "authentication", 0),
        "auth.sso.enabled": ("0", "authentication", 0),
        "auth.sso.provider_name": ("OIDC", "authentication", 0),
        "auth.sso.client_id": ("", "authentication", 0),
        "auth.sso.client_secret": ("", "authentication", 1),
        "auth.sso.issuer": ("", "authentication", 0),
        "auth.sso.authorize_url": ("", "authentication", 0),
        "auth.sso.token_url": ("", "authentication", 0),
        "auth.sso.userinfo_endpoint": ("", "authentication", 0),
        "auth.sso.scope": ("openid email profile", "authentication", 0),
        **{f"provider.{key}.enabled": ("0","providers",0)
           for key in ("openproductsfacts","openbeautyfacts","openpetfoodfacts","openlibrary","goupc_api")},
        **{f"provider.{key}.enabled": ("0","providers",0) for key in ("amazon_sp","amazon_it","icecat","keepa")},
        **{f"provider.{setting}": ("","providers",1) for setting in (
           "icecat.token","amazon_sp.client_id","amazon_sp.client_secret","amazon_sp.refresh_token","keepa.api_key")},
        "provider.icecat.username": ("","providers",0),
        "provider.goupc_api.api_key": ("","providers",1),
        "provider.wikidata.enabled": ("1", "providers", 0),
        "provider.opengtindb.enabled": ("1", "providers", 0),
        "provider.opengtindb.queryid": ("400000000", "providers", 0),
        "provider.upcitemdb.enabled": ("1", "providers", 0),
        "provider.barcodefinder.enabled": ("1", "providers", 0),
        "provider.barcodefinder.endpoint": ("https://api.barcodefinder.info/v1/barcodes/{barcode}", "providers", 0),
        "provider.barcodefinder_web.enabled": ("1", "providers", 0),
        "provider.barcodefinder_web.url": ("https://www.barcodefinder.info/{barcode}", "providers", 0),
        "provider.shoppingscraper.enabled": ("1", "providers", 0),
        "provider.shoppingscraper.url": ("https://shoppingscraper.com/tools/gtin-lookup?gtin={barcode}", "providers", 0),
        "provider.dynamsoft.enabled": ("1", "providers", 0),
        "provider.dynamsoft.url": ("https://www.dynamsoft.com/tools/upc-barcode-lookup/?barcode={barcode}", "providers", 0),
        "provider.openfoodfacts.enabled": ("1", "providers", 0),
        "provider.barcodelookup.enabled": ("0", "providers", 0),
        "provider.barcodelookup.api_key": ("", "providers", 1),
        "plugin.import.inventree.enabled": ("1", "providers", 0),
        "plugin.import.csv.enabled": ("1", "providers", 0),
        "provider.duckduckgo.enabled": ("1", "providers", 0),
        "provider.duckduckgo.query_template": ("{raw} product barcode", "providers", 0),
        "provider.google_web.enabled": ("1", "providers", 0),
        "provider.google_web.query_template": ("{raw} product", "providers", 0),
        "provider.google_web.base_url": ("https://www.google.com/search?q={query}", "providers", 0),
        "provider.google_web.extract_ean_enabled": ("1", "providers", 0),
        "provider.google_web.max_result_pages": ("3", "providers", 0),
        "articles.delete_zero_quantity_batches": ("0", "articles", 0),
        "security.production_mode": (os.getenv("SO_PRODUCTION", "0"), "security", 0),
        "security.csrf_enabled": ("0" if os.getenv("SO_DISABLE_CSRF", "0") == "1" else "1", "security", 0),
        "security.session_minutes": (os.getenv("SO_SESSION_MINUTES", "120"), "security", 0),
        "database.backend": (database_backend(), "database", 0),
    }
    from .plugins.marketplaces import SHOPS
    from .market_api import FIELDS
    for provider, fields in FIELDS.items():
        defaults[f"provider.{provider}.pn_enabled"] = ("0", "providers", 0)
        for key in fields:
            defaults.setdefault(f"provider.{provider}.{key}", ("", "providers", 1))
    for provider in SHOPS:
        defaults[f"provider.{provider}.enabled"] = ("0", "providers", 0)
    execute("DELETE FROM app_config WHERE key LIKE 'provider.amazon.%'")
    execute("DELETE FROM app_config WHERE key LIKE 'provider.google.%'")
    execute("DELETE FROM app_config WHERE key LIKE 'provider.google_free.%'")
    for key, (value, section, is_secret) in defaults.items():
        execute(
            """
            INSERT INTO app_config (key, value, section, is_secret) VALUES (:key, :value, :section, :is_secret)
            ON CONFLICT(key) DO NOTHING
            """,
            {"key": key, "value": value, "section": section, "is_secret": is_secret},
        )


def _seed_initial_admin() -> None:
    username = os.getenv("ADMIN_USERNAME", "admin")
    password = os.getenv("ADMIN_INITIAL_PASSWORD", "admin")
    if get_user_by_username(username):
        return
    execute(
        """
        INSERT INTO users (username, display_name, email, password_hash, auth_type, is_admin, role, is_active)
        VALUES (:username, :display_name, :email, :password_hash, 'local', 1, 'admin', 1)
        """,
        {"username": username, "display_name": "Administrator", "email": os.getenv("ADMIN_EMAIL", ""), "password_hash": generate_password_hash(password)},
    )


def get_config(key: str, default: str = "") -> str:
    row = fetchone("SELECT value FROM app_config WHERE key = :key", {"key": key})
    return str(row["value"]) if row else default


def set_config(key: str, value: str) -> None:
    row = fetchone("SELECT section, is_secret FROM app_config WHERE key = :key", {"key": key})
    section = row["section"] if row else "general"
    is_secret = row["is_secret"] if row else 0
    execute(
        """
        INSERT INTO app_config (key, value, section, is_secret) VALUES (:key, :value, :section, :is_secret)
        ON CONFLICT(key) DO UPDATE SET value=EXCLUDED.value, updated_at=CURRENT_TIMESTAMP
        """,
        {"key": key, "value": value, "section": section, "is_secret": is_secret},
    )


def list_config(section: str | None = None) -> list[dict]:
    if section:
        return fetchall("SELECT * FROM app_config WHERE section = :section ORDER BY key", {"section": section})
    return fetchall("SELECT * FROM app_config ORDER BY section, key")


@transaction()
def upsert_article(article: Article, source: str = "local", raw_payload: object | None = None, quantity: int | None = None, *, category_id: int | None = None, reserved=False) -> None:
    payload = json.dumps(raw_payload or {}, ensure_ascii=False) if not isinstance(raw_payload, str) else raw_payload
    data = asdict(article)
    data.setdefault("provenance", "")
    data.setdefault("brand_image_url", "")
    data.setdefault("quantity_date", "")
    data["barcode"] = normalize_barcode(article.barcode)
    if not data["barcode"]:
        raise ValueError(tr("Codice articolo mancante."))
    from . import warehouse_catalog as catalog
    catalog.lock_code(data["barcode"])
    current = _lock_stock(data["barcode"])
    data["card_uid"] = ""
    if not current or reserved:
        uid = catalog.decide(data["barcode"], locked=True)
        if uid:
            master = fetchone("SELECT brand FROM catalog_cards WHERE uid=:uid", dict(uid=uid))
            data.update(card_uid=uid, name="", brand=master["brand"], description="", image_url="", brand_image_url="")
    elif current["card_uid"]:
        master = fetchone("SELECT * FROM catalog_cards WHERE uid=:uid", dict(uid=current["card_uid"]))
        if all((master[k] or "") == (data[k] or "") for k in ("name","brand","description","image_url")):
            data.update(card_uid=current["card_uid"], name="", description="", image_url="")
    if current:
        data["quantity_date"] = current["quantity_date"]
        quantity = current["quantity"]
    data["quantity"] = int(quantity if quantity is not None else (current["quantity"] if current else 0) or 0)
    data["source"] = source
    data["raw_payload"] = payload
    execute(
        """
        INSERT INTO articles (warehouse_id, card_uid, barcode, name, brand, category, provenance, quantity, quantity_date, price, currency, description, image_url, brand_image_url, source, raw_payload)
        VALUES (:active_wh, :card_uid, :barcode, :name, :brand, :category, :provenance, :quantity, :quantity_date, :price, :currency, :description, :image_url, :brand_image_url, :source, :raw_payload)
        ON CONFLICT(warehouse_id,barcode) DO UPDATE SET
            card_uid=EXCLUDED.card_uid,
            name=EXCLUDED.name,
            brand=EXCLUDED.brand,
            category=EXCLUDED.category,
            provenance=EXCLUDED.provenance,
            quantity=EXCLUDED.quantity,
            quantity_date=EXCLUDED.quantity_date,
            price=EXCLUDED.price,
            currency=EXCLUDED.currency,
            description=EXCLUDED.description,
            image_url=EXCLUDED.image_url,
            brand_image_url=EXCLUDED.brand_image_url,
            source=EXCLUDED.source,
            raw_payload=EXCLUDED.raw_payload,
            updated_at=CURRENT_TIMESTAMP
        """,
        data,
    )
    if current and current["card_uid"] != data["card_uid"]:
        catalog.release_unused(current["card_uid"])
    existing = get_article_category_ids(article.barcode)
    if not existing:
        category_name = article.category.strip()
        if category_id is None:
            category_id = ensure_category(category_name) if category_name else ensure_default_category()
        if category_id:
            assign_article_categories(article.barcode, [category_id])
    if data["quantity"] > 0 and not fetchall("SELECT id FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches WHERE article_barcode = :barcode", {"barcode": normalize_barcode(article.barcode)}):
        create_article_batch(article.barcode, data["quantity"], data.get("quantity_date", "") or "", "", "Batch iniziale creato automaticamente")
    else:
        record_stock(article.barcode, "catalogo")


@transaction()
def update_article_details(barcode: str, name: str, description: str = "", image_url: str = "") -> dict | None:
    normalized = normalize_barcode(barcode)
    from .warehouse_catalog import release_unused
    old = _lock_stock(normalized)
    if not old:
        return None
    execute(
        """
        UPDATE articles
        SET card_uid='', name = :name, description = :description, image_url = :image_url, updated_at = CURRENT_TIMESTAMP
        WHERE warehouse_id=:active_wh AND barcode = :barcode
        """,
        {"barcode": normalized, "name": (name or normalized).strip(), "description": description or "", "image_url": image_url or ""},
    )
    release_unused(old["card_uid"])
    return get_article(normalized)


def _lock_stock(barcode: str) -> dict | None:
    query = "SELECT quantity, quantity_date, card_uid FROM (SELECT * FROM articles WHERE warehouse_id=:active_wh) articles WHERE barcode = :barcode"
    if database_backend() == "postgresql":
        query += " FOR UPDATE"
    return fetchone(query, {"barcode": normalize_barcode(barcode)})


@transaction()
def update_article_quantity(barcode: str, quantity: int, quantity_date: str | None = None, *, location_id=None, serial_numbers="", purchase_url="") -> dict | None:
    normalized = normalize_barcode(barcode)
    current = _lock_stock(normalized)
    if not current:
        return None
    batches = list_article_batches(normalized)
    if len(batches) > 1:
        raise ValueError(tr("Articolo con più batch. Aggiornare la quantità del singolo batch."))
    date = current["quantity_date"] if quantity_date is None else quantity_date[:10]
    if batches:
        stock_codes.remaining(batches[0], quantity, [])
        if serial_numbers:
            raise stock_codes.Conflict(tr("Per aggiungere seriali modifica il lotto esistente."))
        if location_id is not None:
            uid, label = locations.assignment(location_id)
            execute("UPDATE article_batches SET location_id=:uid,location=:label WHERE warehouse_id=:active_wh AND id=:id",
                    dict(uid=uid, label=label, id=batches[0]["id"]))
        execute(
            "UPDATE article_batches SET quantity=:quantity, batch_date=:date, updated_at=CURRENT_TIMESTAMP WHERE warehouse_id=:active_wh AND id=:id",
            {"id": batches[0]["id"], "quantity": quantity, "date": date},
        )
        _sync_article_quantity_from_batches(normalized)
    elif quantity:
        create_article_batch(normalized, quantity, date, serial_numbers=serial_numbers,
                             location_id=location_id or "", purchase_url=purchase_url, notes="Batch creato da aggiornamento quantità")
    elif location_id or serial_numbers or purchase_url:
        raise stock_codes.Conflict(tr("Indica una quantità positiva per creare il primo lotto."))
    else:
        execute("UPDATE articles SET quantity=0, quantity_date=:date, updated_at=CURRENT_TIMESTAMP WHERE warehouse_id=:active_wh AND barcode=:barcode",
                {"barcode": normalized, "date": date})
        record_stock(normalized, "rettifica")
    return get_article(normalized)


def get_article(barcode: str) -> Optional[dict]:
    row = fetchone("SELECT * FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) articles WHERE barcode = :barcode", {"barcode": normalize_barcode(barcode)})
    return _hydrate_article_categories(row) if row else None


def resolve_article_code(value):
    """Follow a former identifier only when it has a single unambiguous owner."""
    code = normalize_barcode(value)
    if not code or fetchone("SELECT barcode FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) articles WHERE barcode=:code", {"code": code}):
        return code
    matches = [row["barcode"] for row in fetchall(
        "SELECT barcode,inventree_data FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) articles WHERE inventree_search LIKE :term",
        {"term": "%" + code + "%"})
        if code in json.loads(row["inventree_data"] or "{}").get("aliases", [])]
    return matches[0] if len(matches) == 1 else code


def _fold_path(text):
    text = unicodedata.normalize("NFD", locations.normalize(text))
    return "".join(c for c in text if not unicodedata.combining(c))


def _article_search(query, params, backend):
    """Match current paths, including ancestors and secondary assignments, before pagination."""
    prefix, colon, rest = query.partition(":")
    field = _fold_path(prefix) if colon and rest.strip() else ""
    category = field in ("categoria", "category", "categorie", "kategorie")
    location = field in ("ubicazione", "location", "emplacement", "lagerort")
    term = rest.strip() if category or location else query
    path = _fold_path(term)
    params["q"] = "%" + term.replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
    params["places"] = [p["uid"] for p in locations.options() if path in _fold_path(p["label"])]
    directory = {c["id"]: c for c in fetchall("SELECT id,name,parent_id FROM (SELECT * FROM categories WHERE warehouse_id=:active_wh) categories")}
    params["categories"] = [c["id"] for c in directory.values()
                            if path in _fold_path(_category_path(c, directory))]
    if backend == "sqlite":
        for key in ("places", "categories"):
            params[key] = json.dumps(params[key])
        by_category = "ac.category_id IN (SELECT value FROM json_each(:categories))"
        by_place = "b.location_id IN (SELECT value FROM json_each(:places))"
    else:
        by_category = "ac.category_id = ANY(:categories)"
        by_place = "b.location_id = ANY(:places)"
    category_test = " ".join((
        "EXISTS (SELECT 1 FROM article_categories ac JOIN categories c ON c.id=ac.category_id AND c.warehouse_id=ac.warehouse_id",
        "WHERE ac.warehouse_id=:active_wh AND ac.article_barcode=a.barcode AND (", by_category,
        "" if category else "OR c.description LIKE :q ESCAPE '!'", "))"))
    if category:
        return category_test
    location_test = " ".join((
        "a.barcode IN (SELECT b.article_barcode FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) b WHERE", by_place,
        "OR (coalesce(b.location_id,'')='' AND b.location LIKE :q ESCAPE '!')",
        "" if location else "OR b.batch_code LIKE :q ESCAPE '!' OR b.serial_numbers LIKE :q ESCAPE '!'", ")"))
    if location:
        result = location_test
    else:
        columns = ("barcode", "name", "brand", "provenance", "category", "description",
                   "shared_data", "inventree_search", "item_barcode", "pn_barcode")
        text = " OR ".join(f"a.{column} LIKE :q ESCAPE '!'" for column in columns)
        assigned = """EXISTS (SELECT 1 FROM (SELECT * FROM work_records WHERE warehouse_id=:active_wh) w WHERE w.article=a.barcode
                       AND w.kind='lent' AND w.payload LIKE :q ESCAPE '!')"""
        result = f"({text} OR {category_test} OR {location_test} OR {assigned})"
    return result if backend == "sqlite" else result.replace(" LIKE ", " ILIKE ")


def list_articles(query: str = "", min_quantity: int | None = None) -> list[dict]:
    params: dict[str, object] = {}
    conditions: list[str] = []
    backend = database_backend()
    if query:
        conditions.append(_article_search(query, params, backend))
    if min_quantity is not None:
        params["min_quantity"] = int(min_quantity)
        conditions.append("COALESCE(a.quantity, 0) > :min_quantity")

    where_sql = " WHERE " + " AND ".join(conditions) if conditions else ""
    order_sql = "a.name COLLATE NOCASE" if backend == "sqlite" else "lower(a.name)"
    # Conditions and ordering above are constants. Search terms use bind variables.
    sql = "SELECT a.* FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) a\n" + where_sql + "\nORDER BY " + order_sql  # nosec B608
    rows = fetchall(sql, params)
    return [_hydrate_article_categories(row) for row in rows]


@transaction()
def import_articles(articles: Iterable[Article], source: str) -> int:
    count = 0
    for article in articles:
        upsert_article(article, source=source)
        count += 1
    return count


def _category_path(row: dict, directory=None) -> str:
    if not row:
        return ""
    names = [row["name"]]
    parent_id = row.get("parent_id")
    seen = {row["id"]}
    while parent_id and parent_id not in seen:
        parent = (directory.get(parent_id) if directory is not None else
                  fetchone("SELECT id, name, parent_id FROM (SELECT * FROM categories WHERE warehouse_id=:active_wh) categories WHERE id = :id", {"id": parent_id}))
        if not parent:
            break
        seen.add(parent["id"])
        names.insert(0, parent["name"])
        parent_id = parent.get("parent_id")
    return " / ".join(names)


def _hydrate_article_categories(article: dict) -> dict:
    article = dict(article)
    article["catalog_shared"] = bool(article.pop("card_uid", ""))
    categories = fetchall(
        """
        SELECT c.id, c.name, c.description, c.color, c.parent_id
        FROM (SELECT * FROM categories WHERE warehouse_id=:active_wh) c
        JOIN (SELECT * FROM article_categories WHERE warehouse_id=:active_wh) ac ON ac.category_id = c.id
        WHERE ac.article_barcode = :barcode
        ORDER BY lower(c.name)
        """,
        {"barcode": article.get("barcode", "")},
    )
    hydrated=[]
    for cat in categories:
        item=dict(cat)
        item["path"]=_category_path(item)
        hydrated.append(item)
    article.pop("inventree_search", None)
    article["inventree"] = json.loads(article.pop("inventree_data", "") or "{}")
    article["shared"] = json.loads(article.pop("shared_data", "") or "{}")
    data = article["inventree"]
    article["product_code"] = article["shared"].get("code") or data.get("product_code") or data.get("ipn") or next(
        (item["code"] for role in ("manufacturers", "suppliers") for item in data.get(role, [])
         if item.get("code")), article["barcode"])
    article["categories"] = hydrated
    article["category_ids"] = [int(c["id"]) for c in hydrated]
    article["batches"] = list_article_batches(article.get("barcode", ""))
    article["batch_total"] = sum(int(batch.get("quantity") or 0) for batch in article["batches"])
    if article["batches"]:
        article["quantity"] = article["batch_total"]
    return article


def list_categories() -> list[dict]:
    rows = fetchall(
        """
        SELECT c.*, COALESCE(article_counts.count, 0) AS direct_article_count, COALESCE(child_counts.count, 0) AS child_count
        FROM (SELECT * FROM categories WHERE warehouse_id=:active_wh) c
        LEFT JOIN (SELECT category_id, COUNT(*) AS count FROM (SELECT * FROM article_categories WHERE warehouse_id=:active_wh) article_categories GROUP BY category_id) article_counts ON article_counts.category_id = c.id
        LEFT JOIN (SELECT parent_id, COUNT(*) AS count FROM (SELECT * FROM categories WHERE warehouse_id=:active_wh) categories WHERE parent_id IS NOT NULL GROUP BY parent_id) child_counts ON child_counts.parent_id = c.id
        ORDER BY COALESCE(c.parent_id, c.id), c.parent_id IS NOT NULL, lower(c.name)
        """
    )
    result=[]
    for row in rows:
        item=dict(row)
        item["path"]=_category_path(item)
        item["direct_article_count"] = int(item.get("direct_article_count") or 0)
        item["article_count"] = item["direct_article_count"]
        result.append(item)

    by_parent: dict[object, list[dict]] = {}
    for item in result:
        by_parent.setdefault(item.get("parent_id"), []).append(item)

    def total_for(category: dict) -> int:
        total = int(category.get("direct_article_count") or 0)
        for child in by_parent.get(category.get("id"), []):
            total += total_for(child)
        category["article_count"] = total
        return total

    for item in result:
        if not item.get("parent_id"):
            total_for(item)
    return result


def get_category(category_id: int) -> Optional[dict]:
    row = fetchone("SELECT * FROM (SELECT * FROM categories WHERE warehouse_id=:active_wh) categories WHERE id = :id", {"id": int(category_id)})
    if not row:
        return None
    item=dict(row)
    item["path"]=_category_path(item)
    return item


def _lock_categories():
    if database_backend() == "postgresql":
        execute("LOCK TABLE categories IN SHARE ROW EXCLUSIVE MODE")


def _sibling(name, parent_id, exclude=None):
    rows = fetchall("""SELECT id,name FROM (SELECT * FROM categories WHERE warehouse_id=:active_wh) categories
        WHERE coalesce(parent_id,0)=coalesce(:parent,0) ORDER BY id""", {"parent":parent_id})
    matches = [r for r in rows if r["id"] != exclude and r["name"].strip().casefold() == name.casefold()]
    if matches:
        return next((r["id"] for r in matches if r["name"] == name), matches[0]["id"])
    return None


@transaction()
def save_category(name, description, color, category_id, parent_id):
    _lock_categories()
    if _sibling(name.strip(), parent_id, category_id):
        raise stock_codes.Conflict(tr("Questa categoria esiste già nello stesso percorso. Scegli un altro nome o una categoria superiore diversa."))
    return upsert_category(name, description, color, category_id, parent_id)


@transaction()
def ensure_category(name, parent_id=None, description="", color=""):
    """Reusing a category must not overwrite its metadata or change its path."""
    _lock_categories()
    return _sibling(name.strip(), parent_id) or upsert_category(name, description, color, parent_id=parent_id)


@transaction()
def upsert_category(name: str, description: str = "", color: str = "", category_id: int | None = None, parent_id: int | None = None) -> int | None:
    name = (name or "").strip()
    if not name:
        return None
    _lock_categories()
    parent_id = int(parent_id) if parent_id else None
    if category_id is not None and not get_category(category_id):
        raise stock_codes.Conflict(tr("Categoria non trovata. Aggiorna la pagina."))
    if parent_id is not None and not get_category(parent_id):
        raise stock_codes.Conflict(tr("Categoria superiore non trovata."))
    if category_id and parent_id in _category_descendant_ids(category_id):
        raise stock_codes.Conflict(tr("Una categoria non può dipendere da sé o da una sua sottocategoria."))
    other = _sibling(name, parent_id, category_id)
    if other and category_id:
        raise stock_codes.Conflict(tr("Nome categoria già in uso in questo percorso."))
    category_id = category_id or other
    params = dict(id=category_id, name=name, description=description or "", color=color or "", parent_id=parent_id)
    if category_id:
        execute("""UPDATE articles SET category=:name WHERE warehouse_id=:active_wh AND category=(SELECT name FROM (SELECT * FROM categories WHERE warehouse_id=:active_wh) categories WHERE id=:id)
                AND barcode IN (SELECT article_barcode FROM (SELECT * FROM article_categories WHERE warehouse_id=:active_wh) article_categories WHERE category_id=:id)""", params)
        execute("""UPDATE categories SET name=:name, description=:description, color=:color,
                parent_id=:parent_id, updated_at=CURRENT_TIMESTAMP WHERE warehouse_id=:active_wh AND id=:id""", params)
        return category_id
    return fetchone("""INSERT INTO categories (warehouse_id, name,description,color,parent_id)
                        VALUES (:active_wh, :name,:description,:color,:parent_id) RETURNING id""", params)["id"]


def ensure_default_category() -> int:
    return ensure_category("Senza categoria", description="Categoria predefinita per articoli non ancora classificati")


def get_article_category_ids(barcode: str) -> list[int]:
    rows = fetchall(
        "SELECT category_id FROM (SELECT * FROM article_categories WHERE warehouse_id=:active_wh) article_categories WHERE article_barcode = :barcode ORDER BY category_id",
        {"barcode": normalize_barcode(barcode)},
    )
    return [int(row["category_id"]) for row in rows]


@transaction()
def assign_article_categories(barcode: str, category_ids: Iterable[int], require_at_least_one: bool = True) -> None:
    normalized = normalize_barcode(barcode)
    ids = []
    for value in category_ids:
        try:
            cid = int(value)
        except (TypeError, ValueError):
            continue
        if cid not in ids and get_category(cid):
            ids.append(cid)
    if require_at_least_one and not ids:
        raise ValueError(tr("Ogni articolo deve conservare almeno una categoria."))
    execute("DELETE FROM article_categories WHERE warehouse_id=:active_wh AND article_barcode = :barcode", {"barcode": normalized})
    for cid in ids:
        execute(
            """
            INSERT INTO article_categories (warehouse_id, article_barcode, category_id)
            VALUES (:active_wh, :barcode, :category_id)
            ON CONFLICT(article_barcode, category_id) DO NOTHING
            """,
            {"barcode": normalized, "category_id": cid},
        )


def _category_descendant_ids(category_id: int) -> list[int]:
    pending = [int(category_id)]
    result: list[int] = []
    while pending:
        current = pending.pop(0)
        if current in result:
            continue
        result.append(current)
        children = fetchall("SELECT id FROM (SELECT * FROM categories WHERE warehouse_id=:active_wh) categories WHERE parent_id = :id", {"id": current})
        pending.extend(int(row["id"]) for row in children)
    return result


def _ensure_articles_have_category(barcodes: list[str]) -> None:
    if not barcodes:
        return
    default_id = ensure_default_category()
    for barcode in sorted(set(barcodes)):
        existing = fetchone("SELECT COUNT(*) AS count FROM (SELECT * FROM article_categories WHERE warehouse_id=:active_wh) article_categories WHERE article_barcode = :barcode", {"barcode": barcode})
        if int(existing["count"] if existing else 0) == 0 and default_id:
            execute(
                "INSERT INTO article_categories (warehouse_id, article_barcode, category_id) VALUES (:active_wh, :barcode, :category_id)",
                {"barcode": barcode, "category_id": int(default_id)},
            )


@transaction()
def delete_category(category_id: int) -> tuple[bool, str]:
    category_id = int(category_id)
    if database_backend() == "postgresql":
        execute("LOCK TABLE categories IN SHARE ROW EXCLUSIVE MODE")
    if not fetchone("SELECT id FROM (SELECT * FROM categories WHERE warehouse_id=:active_wh) categories WHERE id = :id", {"id": category_id}):
        return False, tr("Categoria non trovata.")
    ids = _category_descendant_ids(category_id)
    article_rows = []
    for cid in ids:
        article_rows.extend(fetchall("SELECT DISTINCT article_barcode FROM (SELECT * FROM article_categories WHERE warehouse_id=:active_wh) article_categories WHERE category_id = :id", {"id": cid}))
    affected_barcodes = [row["article_barcode"] for row in article_rows]
    for cid in ids:
        execute("DELETE FROM article_categories WHERE warehouse_id=:active_wh AND category_id = :id", {"id": cid})
    # cancellare prima i figli evita violazioni dei vincoli parent_id
    for cid in reversed(ids):
        execute("DELETE FROM categories WHERE warehouse_id=:active_wh AND id = :id", {"id": cid})
    _ensure_articles_have_category(affected_barcodes)
    for barcode in set(affected_barcodes):
        execute("""UPDATE articles SET category=(SELECT c.name FROM (SELECT * FROM categories WHERE warehouse_id=:active_wh) c
            JOIN (SELECT * FROM article_categories WHERE warehouse_id=:active_wh) ac ON ac.category_id=c.id WHERE ac.article_barcode=:key
            ORDER BY c.id LIMIT 1) WHERE warehouse_id=:active_wh AND barcode=:key""", {"key":barcode})
    child_count = max(0, len(ids) - 1)
    return True, tr("Categoria eliminata. Sottocategorie eliminate: {}.", child_count)


@transaction()
def delete_article(barcode: str) -> bool:
    normalized = normalize_barcode(barcode)
    locked = _lock_stock(normalized)
    if not locked:
        return False
    if locked["quantity"] or fetchone(
            "SELECT id FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches WHERE article_barcode=:code AND quantity<>0 LIMIT 1", {"code": normalized}):
        raise ValueError(tr("Eliminazione bloccata. L’articolo ha ancora una giacenza."))
    from .plugins.workshop.store import move_identity
    move_identity(normalized)
    record_stock(normalized, "eliminazione")
    execute("DELETE FROM article_batches WHERE warehouse_id=:active_wh AND article_barcode = :barcode", {"barcode": normalized})
    execute("DELETE FROM article_categories WHERE warehouse_id=:active_wh AND article_barcode = :barcode", {"barcode": normalized})
    result = execute("DELETE FROM articles WHERE warehouse_id=:active_wh AND barcode = :barcode", {"barcode": normalized})
    from .warehouse_catalog import release_unused
    release_unused(locked["card_uid"])
    return bool(getattr(result, "rowcount", 0))


def label_stock(barcode, *, lock=False):
    """Compare the reviewed article with the current stock under the writer lock."""
    if lock:
        _lock_stock(barcode)
    return fetchone("""
        SELECT name, quantity, COALESCE((SELECT MAX(id) FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches
          WHERE article_barcode = a.barcode), 0) AS last_batch
        FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) a WHERE barcode = :barcode
    """, {"barcode": barcode})


@transaction()
def create_article_batch(barcode: str, quantity: int, batch_date: str = "", serial_numbers: str = "", notes: str = "", batch_code: str = "", purchase_unit_price: str = "", location: str = "", purchase_currency: str = "", location_id: str = "", *, purchase_url: str = "") -> dict | None:
    normalized = normalize_barcode(barcode)
    if not _lock_stock(normalized):
        return None
    serial_numbers = stock_codes.validate(normalized, serial_numbers, quantity)
    location_id, location = locations.assignment(location_id, location)
    row = fetchone(
        """
        INSERT INTO article_batches (warehouse_id, article_barcode, batch_date, batch_code, quantity, purchase_unit_price, serial_numbers, notes, location, purchase_currency, location_id, purchase_url)
        VALUES (:active_wh, :barcode, :batch_date, :batch_code, :quantity, :purchase_unit_price, :serial_numbers, :notes, :location, :currency, :location_id, :purchase_url) RETURNING id
        """,
        {"barcode": normalized, "batch_date": (batch_date or "")[:10], "batch_code": (batch_code or "").strip(), "quantity": int(quantity or 0), "purchase_unit_price": (purchase_unit_price or "").strip(), "serial_numbers": serial_numbers or "", "notes": notes or "", "location": location, "location_id": location_id, "currency": purchase_currency or "", "purchase_url": profiles.purchase_link(purchase_url)},
    )
    _sync_article_quantity_from_batches(normalized)
    return get_article_batch(int(row["id"])) if row else None


@transaction()
def delete_article_batch(batch_id: int) -> dict | None:
    batch = get_article_batch(int(batch_id))
    if not batch:
        return None
    barcode = normalize_barcode(batch["article_barcode"])
    _lock_stock(barcode)
    execute("DELETE FROM article_batches WHERE warehouse_id=:active_wh AND id = :id", {"id": int(batch_id)})
    _sync_article_quantity_from_batches(barcode, "lotto rimosso")
    return {"deleted": True, "article_barcode": barcode, "id": int(batch_id)}


def batch_state(batch):
    """Include the destination and editable fields when comparing a reviewed lot under lock."""
    return [batch[k] for k in ("id", "quantity", "serial_numbers", "location_id", "batch_code", "notes",
                                "batch_date", "purchase_unit_price", "purchase_currency", "purchase_url")]


@transaction()
def update_article_batch(batch_id: int, quantity: int, batch_date: str = "", serial_numbers: str | None = None, notes: str = "", delete_if_zero: bool = False, batch_code: str | None = None, purchase_unit_price: str | None = None, location: str | None = None, purchase_currency: str | None = None, location_id: str | None = None, *, removed_serials=None, expected=None, purchase_url=None, reason="lotto") -> dict | None:
    existing = get_article_batch(int(batch_id))
    if not existing:
        return None
    barcode = existing["article_barcode"]
    _lock_stock(barcode)
    existing = get_article_batch(batch_id)
    if not existing or existing["article_barcode"] != barcode or (expected is not None and
            batch_state(existing) != expected):
        raise stock_codes.Conflict(tr("Il lotto è cambiato. Ricarica la scheda prima di confermare."))
    quantity_int = int(quantity or 0)
    if removed_serials is not None:
        if serial_numbers is not None:
            raise stock_codes.Conflict(tr("Scegli lo scarico oppure la modifica dei seriali."))
        serial_numbers = stock_codes.remaining(existing, quantity_int, removed_serials)
    elif serial_numbers is None:
        serial_numbers = stock_codes.remaining(existing, quantity_int, [])
    if delete_if_zero and quantity_int <= 0:
        return delete_article_batch(int(batch_id))
    serial_numbers = stock_codes.validate(barcode, serial_numbers, quantity_int, batch_id)
    if location_id is not None or location is not None:
        location_id, location = locations.assignment(location_id, location)
    execute(
        """
        UPDATE article_batches
        SET quantity = :quantity, purchase_url=COALESCE(:purchase_url,purchase_url), purchase_currency=COALESCE(:currency,purchase_currency), location = COALESCE(:location, location), location_id=COALESCE(:location_id, location_id), batch_date = :batch_date, batch_code = :batch_code, purchase_unit_price = :purchase_unit_price, serial_numbers = :serial_numbers, notes = :notes, updated_at = CURRENT_TIMESTAMP
        WHERE warehouse_id=:active_wh AND id = :id
        """,
        {
            "id": int(batch_id),
            "quantity": quantity_int,
            "currency": purchase_currency,
            "purchase_url": profiles.purchase_link(purchase_url) if purchase_url is not None else None,
            "location": location, "location_id": location_id,
            "batch_date": (batch_date or "")[:10],
            "batch_code": ((existing.get("batch_code") or "") if batch_code is None else (batch_code or "")).strip(),
            "purchase_unit_price": ((existing.get("purchase_unit_price") or "") if purchase_unit_price is None else (purchase_unit_price or "")).strip(),
            "serial_numbers": serial_numbers or "",
            "notes": notes or "",
        },
    )
    _sync_article_quantity_from_batches(existing["article_barcode"],reason)
    return get_article_batch(int(batch_id))


def list_article_batches(barcode: str) -> list[dict]:
    rows = fetchall("SELECT b.*,l.label AS shelf_label FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) b LEFT JOIN (SELECT * FROM locations WHERE warehouse_id=:active_wh) l ON b.location_id=l.uid WHERE b.article_barcode = :barcode ORDER BY COALESCE(batch_date, '') DESC, b.id DESC", {"barcode": normalize_barcode(barcode)})
    batches=[]
    for row in rows:
        item=dict(row)
        item["location"] = item.pop("shelf_label") or item["location"] or ""
        item["documents"]=list_batch_documents(int(item["id"]))
        batches.append(item)
    return batches


def _sync_article_quantity_from_batches(barcode: str, reason="lotto") -> None:
    row = fetchone("SELECT COALESCE(SUM(quantity), 0) AS total, MAX(batch_date) AS last_date FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches WHERE article_barcode = :barcode", {"barcode": normalize_barcode(barcode)})
    if row:
        from .plugins.workshop.store import check_stock
        check_stock(normalize_barcode(barcode), row["total"])
        execute("UPDATE articles SET quantity = :quantity, quantity_date = :quantity_date, updated_at=CURRENT_TIMESTAMP WHERE warehouse_id=:active_wh AND barcode = :barcode", {"quantity": int(row["total"] or 0), "quantity_date": row["last_date"] or "", "barcode": normalize_barcode(barcode)})
        record_stock(barcode, reason)


def get_article_batch(batch_id: int) -> dict | None:
    row = fetchone("SELECT b.*,l.label AS shelf_label, a.name AS article_name, a.brand AS article_brand, a.image_url AS article_image_url FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) b JOIN (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) a ON a.barcode = b.article_barcode LEFT JOIN (SELECT * FROM locations WHERE warehouse_id=:active_wh) l ON b.location_id=l.uid WHERE b.id = :id", {"id": int(batch_id)})
    if not row:
        return None
    item=dict(row)
    item["location"] = item.pop("shelf_label") or item["location"] or ""
    item["documents"]=list_batch_documents(int(batch_id))
    return item


@transaction()
def add_batch_document(batch_id: int, original_filename: str, stored_filename: str, content_type: str, size_bytes: int, kind="Altro", retain_until="") -> dict | None:
    batch = get_article_batch(batch_id)
    if not batch or not _lock_stock(batch["article_barcode"]):
        return None
    batch = get_article_batch(batch_id)
    if not batch:
        return None
    row = fetchone(
        """
        INSERT INTO batch_documents (warehouse_id, batch_id, original_filename, stored_filename, content_type, size_bytes, kind, retain_until, article_barcode, article_name, batch_label)
        VALUES (:active_wh, :batch_id, :original_filename, :stored_filename, :content_type, :size_bytes, :kind, :until, :code, :name, :label) RETURNING id
        """,
        {"batch_id": int(batch_id), "original_filename": original_filename, "stored_filename": stored_filename, "content_type": content_type or "", "size_bytes": int(size_bytes or 0),
         "kind":kind, "until":retain_until, "code":batch["article_barcode"], "name":batch["article_name"], "label":batch["batch_code"]},
    )
    return get_batch_document(int(row["id"])) if row else None


def list_batch_documents(batch_id: int) -> list[dict]:
    return fetchall("SELECT * FROM (SELECT * FROM batch_documents WHERE warehouse_id=:active_wh) batch_documents WHERE batch_id = :batch_id ORDER BY created_at DESC, id DESC", {"batch_id": int(batch_id)})


def get_batch_document(document_id: int) -> dict | None:
    row = fetchone("SELECT * FROM (SELECT * FROM batch_documents WHERE warehouse_id=:active_wh) batch_documents WHERE id = :id", {"id": int(document_id)})
    return dict(row) if row else None


def list_articles_by_category(query: str = "", min_quantity: int | None = None) -> list[dict]:
    return group_articles(list_articles(query, min_quantity=min_quantity))


def group_articles(articles: list[dict]) -> list[dict]:
    groups_by_id: dict[str, dict] = {}
    uncategorized = {"id": "uncategorized", "name": "Senza categoria", "description": "Articoli non ancora classificati", "articles": []}
    for article in articles:
        cats = article.get("categories", [])
        if not cats:
            uncategorized["articles"].append(article)
            continue
        for cat in cats:
            key = str(cat["id"])
            group_name = cat.get("path") or cat["name"]
            groups_by_id.setdefault(key, {"id": cat["id"], "name": group_name, "description": cat.get("description", ""), "color": cat.get("color", ""), "articles": []})["articles"].append(article)
    groups = sorted(groups_by_id.values(), key=lambda g: str(g["name"]).lower())
    if uncategorized["articles"]:
        groups.append(uncategorized)
    return groups

def brand_names(article):
    data = article.get("inventree") or json.loads(article.get("inventree_data") or "{}")
    names = {m["name"] for m in data.get("manufacturers", []) if m.get("name")}
    if article.get("brand"):
        names.add(article["brand"])
    return names


def list_articles_by_brand(brand: str) -> list[dict]:
    name = brand.strip()
    rows = fetchall("SELECT * FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) articles WHERE brand=:name OR inventree_data <> '' ORDER BY lower(name)",
                    {"name": name})
    return [_hydrate_article_categories(row) for row in rows if name in brand_names(row)]


def upsert_brand(name: str, website_url: str = "", logo_url: str = "", source_url: str = "", raw_payload: object | None = None) -> dict | None:
    name = (name or "").strip()
    if not name:
        return None
    payload = json.dumps(raw_payload or {}, ensure_ascii=False) if not isinstance(raw_payload, str) else raw_payload
    execute(
        """
        INSERT INTO brands (warehouse_id, name, website_url, logo_url, source_url, raw_payload)
        VALUES (:active_wh, :name, :website_url, :logo_url, :source_url, :raw_payload)
        ON CONFLICT(warehouse_id,name) DO UPDATE SET website_url=EXCLUDED.website_url, logo_url=EXCLUDED.logo_url, source_url=EXCLUDED.source_url, raw_payload=EXCLUDED.raw_payload, updated_at=CURRENT_TIMESTAMP
        """,
        {"name": name, "website_url": website_url or "", "logo_url": logo_url or "", "source_url": source_url or "", "raw_payload": payload},
    )
    return get_brand(name)


def get_brand(name: str) -> Optional[dict]:
    row = fetchone("SELECT * FROM (SELECT * FROM brands WHERE warehouse_id=:active_wh) brands WHERE name = :name", {"name": (name or "").strip()})
    return dict(row) if row else None


def list_brands() -> list[dict]:
    producers = {row["name"]: dict(row, image_url=row.get("logo_url"), article_count=0, total_quantity=0)
                 for row in fetchall("SELECT name,website_url,logo_url,source_url,profile_data FROM (SELECT * FROM brands WHERE warehouse_id=:active_wh) brands WHERE name<>''")}
    codes = {}
    for article in fetchall("SELECT brand,brand_image_url,inventree_data,quantity FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) articles"):
        for manufacturer in json.loads(article.get("inventree_data") or "{}").get("manufacturers", []):
            if manufacturer.get("code"):
                codes.setdefault(manufacturer.get("name"), set()).add(manufacturer["code"])
        for name in brand_names(article):
            producer = producers.setdefault(name, dict(name=name, website_url="", article_count=0, total_quantity=0))
            producer["article_count"] += 1
            producer["total_quantity"] += int(article["quantity"] or 0)
            if name == article["brand"] and not producer.get("image_url"):
                producer["image_url"] = article.get("brand_image_url")
    for name, row in producers.items():
        row["terms"] = " ".join(filter(None, (name, row.get("website_url"), row.get("source_url"),
                                              *profiles.read(row).values(), *sorted(codes.get(name, ())))))
    return sorted(producers.values(), key=lambda p: p["name"].casefold())


def delete_brand(name: str) -> tuple[bool, str]:
    normalized = (name or "").strip()
    if list_articles_by_brand(normalized):
        return False, tr("Il produttore è ancora associato ad articoli. Modifica prima gli articoli collegati.")
    result = execute("DELETE FROM brands WHERE warehouse_id=:active_wh AND name = :name", {"name": normalized})
    return bool(getattr(result, "rowcount", 0)), tr("Produttore eliminato.")


def update_brand_metadata(name: str, website_url: str = "", logo_url: str = "", source_url: str = "", clear_logo: bool = False) -> dict | None:
    name = (name or "").strip()
    if not name:
        return None
    if clear_logo:
        upsert_brand(name, website_url=website_url, logo_url="", source_url=source_url or website_url, raw_payload={"source": "manual_brand_update", "logo_cleared": True})
        execute(
            "UPDATE articles SET brand_image_url = '', updated_at = CURRENT_TIMESTAMP WHERE warehouse_id=:active_wh AND brand = :name",
            {"name": name},
        )
    else:
        upsert_brand(name, website_url=website_url, logo_url=logo_url, source_url=source_url or website_url, raw_payload={"source": "manual_brand_update"})
        if logo_url:
            execute(
                "UPDATE articles SET brand_image_url = :logo_url, updated_at = CURRENT_TIMESTAMP WHERE warehouse_id=:active_wh AND brand = :name",
                {"name": name, "logo_url": logo_url},
            )
    return get_brand_summary(name)


def get_brand_summary(brand: str) -> Optional[dict]:
    articles = list_articles_by_brand(brand)
    registry = get_brand(brand) or {}
    if not articles and not registry:
        return None
    first_with_logo = next((a for a in articles if a["brand"] == brand and a.get("brand_image_url")), {})
    logo_url = registry.get("logo_url") or first_with_logo.get("brand_image_url", "")
    return {
        "name": brand,
        "profile": profiles.read(registry),
        "image_url": logo_url,
        "brand_image_url": logo_url,
        "website_url": registry.get("website_url", ""),
        "source_url": registry.get("source_url", ""),
        "raw_payload": registry.get("raw_payload", ""),
        "article_count": len(articles),
        "total_quantity": sum(int(a.get("quantity") or 0) for a in articles),
        "provenances": sorted({a.get("provenance") or "" for a in articles if a.get("provenance")}),
        "articles": articles,
    }


def list_users() -> list[dict]:
    return fetchall("SELECT id, username, display_name, email, auth_type, external_id, is_admin, role, is_active, created_at FROM users ORDER BY username")


def get_user_by_id(user_id: int) -> Optional[dict]:
    return fetchone("SELECT * FROM users WHERE id = :id", {"id": user_id})


def get_user_by_username(username: str) -> Optional[dict]:
    return fetchone("SELECT * FROM users WHERE username = :username", {"username": username})


@transaction()
def upsert_user(username: str, display_name: str, email: str, auth_type: str, password: str | None = None, external_id: str = "", role: str = "reader", is_admin: bool | None = None, is_active: bool = True, *, warehouse_ids=None) -> None:
    role = role if role in {"reader", "writer", "admin"} else "reader"
    admin_flag = (role == "admin") if is_admin is None else bool(is_admin or role == "admin")
    existing = get_user_by_username(username)
    if existing and (password or not is_active or existing["auth_type"] != auth_type
                     or (existing.get("external_id") or "") != external_id or existing["role"] != role
                     or bool(existing["is_admin"]) != admin_flag):
        execute("DELETE FROM device_logins WHERE user_id=:id", {"id": existing["id"]})
    password_hash = generate_password_hash(password) if password else (existing or {}).get("password_hash", "")
    execute(
        """
        INSERT INTO users (username, display_name, email, password_hash, auth_type, external_id, is_admin, role, is_active)
        VALUES (:username, :display_name, :email, :password_hash, :auth_type, :external_id, :is_admin, :role, :is_active)
        ON CONFLICT(username) DO UPDATE SET
            display_name=EXCLUDED.display_name,
            email=EXCLUDED.email,
            password_hash=EXCLUDED.password_hash,
            auth_type=EXCLUDED.auth_type,
            external_id=EXCLUDED.external_id,
            is_admin=EXCLUDED.is_admin,
            role=EXCLUDED.role,
            is_active=EXCLUDED.is_active,
            updated_at=CURRENT_TIMESTAMP
        """,
        {
            "username": username,
            "display_name": display_name,
            "email": email,
            "password_hash": password_hash,
            "auth_type": auth_type,
            "external_id": external_id,
            "is_admin": _bool(admin_flag),
            "role": role,
            "is_active": _bool(is_active),
        },
    )
    if warehouse_ids is not None or (existing and existing["is_admin"] and not admin_flag):
        from .warehouses import assign
        assign(get_user_by_username(username)["id"], warehouse_ids or [])


def add_audit_log(actor: str, action: str, target: str = "", details: str = "", ip_address: str = "", user_agent: str = "") -> None:
    execute("""INSERT INTO audit_log (actor, action, target, details, ip_address, user_agent) VALUES (:actor, :action, :target, :details, :ip_address, :user_agent)""", {"actor": actor or "system", "action": action, "target": target, "details": details[:2000], "ip_address": ip_address[:80], "user_agent": user_agent[:300]})

def list_audit_logs(limit: int = 200) -> list[dict]:
    return fetchall("SELECT * FROM audit_log ORDER BY id DESC LIMIT :limit", {"limit": int(limit)})

def list_migrations() -> list[dict]:
    return fetchall("SELECT * FROM app_schema_migrations ORDER BY version")


def check_transfer_serials(serials, selected, amount, expected):
    if (len(selected) != len(set(selected)) or not set(selected).issubset(serials)
            or (serials and (len(serials) != len({s.casefold() for s in serials})
                             or len(serials) > expected or len(selected) > amount
                             or len(serials) - len(selected) > expected - amount))):
        raise ValueError(tr("Verifica i seriali selezionati e le quantità nelle due ubicazioni."))


@transaction()
def transfer_batch(batch_id, destination, amount, expected, origin, selected):
    """Move a lot or split it without booking a stock variation or duplicating documents."""
    row = fetchone("SELECT article_barcode FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches WHERE id=:id", {"id": batch_id})
    if not row or not _lock_stock(row["article_barcode"]):
        raise LookupError
    uid, label = locations.assignment(destination)
    if database_backend() == "postgresql":
        fetchone("SELECT id FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches WHERE id=:id FOR UPDATE", {"id": batch_id})
    batch = get_article_batch(batch_id)
    if (not batch or batch["article_barcode"] != row["article_barcode"]
            or (batch["location_id"] or "") != origin or batch["quantity"] != expected):
        raise LookupError
    if not uid or uid == origin or not 0 < amount <= expected:
        raise ValueError(tr("Scegli una diversa ubicazione e una quantità disponibile."))
    params = dict(batch, uid=uid, label=label, amount=amount)
    if amount == expected:
        execute("""UPDATE article_batches SET location_id=:uid, location=:label,
                   updated_at=CURRENT_TIMESTAMP WHERE warehouse_id=:active_wh AND id=:id""", params)
        return batch_id
    serials = [s.strip() for s in (batch["serial_numbers"] or "").splitlines() if s.strip()]
    check_transfer_serials(serials, selected, amount, expected)
    moved = set(selected)
    params.update(remaining="\n".join(s for s in serials if s not in moved),
                  moved="\n".join(s for s in serials if s in moved),
                  lineage=f"{batch['transfer_path'] or ''}{batch_id} ")
    execute("""UPDATE article_batches SET quantity=quantity-:amount, serial_numbers=:remaining,
               updated_at=CURRENT_TIMESTAMP WHERE warehouse_id=:active_wh AND id=:id""", params)
    part = fetchone("""INSERT INTO article_batches
        (warehouse_id, article_barcode, batch_date, batch_code, quantity, purchase_unit_price, purchase_currency,
         serial_numbers, notes, location, location_id, offer_data, transfer_path, purchase_url)
        VALUES (:active_wh, :article_barcode, :batch_date, :batch_code, :amount, :purchase_unit_price, :purchase_currency,
                :moved, :notes, :label, :uid, :offer_data, :lineage, :purchase_url) RETURNING id""", params)
    return int(part["id"])
