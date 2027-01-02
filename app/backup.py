"""Administrative archive, with a consistent database snapshot for both backends."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import zipfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from tempfile import SpooledTemporaryFile, TemporaryDirectory

from psycopg import sql
from sqlalchemy import inspect

from .database import database_backend, transaction, fetchall
from .db import list_articles, list_categories, list_config, list_migrations, list_users
from .metadata import APP_BUILD, APP_CREATOR, APP_LICENSE, APP_NAME, APP_VERSION
from .paths import project_path
from .i18n import tr

TABLES = (
    "articles", "categories", "brands", "article_categories", "locations", "article_batches",
    "batch_documents", "users", "warehouses", "warehouse_access", "catalog_cards", "app_config", "app_schema_migrations", "audit_log", "inventory_history", "work_records",
)
PG_FORMAT = "store-organizer-pg-csv-v1"


def compatible_tables(tables):
    from .warehouse_schema import GLOBAL
    old = set(TABLES) - set(GLOBAL)
    return tables in (set(TABLES), old, old - {"work_records"}, old - {"work_records","locations"},
                      old - {"work_records","locations","inventory_history"})


def _warehouse_index():
    from .database import maintenance_scope
    from .plugins.workshop.store import read, records
    rows = fetchall("SELECT * FROM warehouses ORDER BY id")
    for row in rows:
        with maintenance_scope(row["id"]):
            row["spatial"] = read("spatial","main")
            # All geometry and textures are embedded in work_records. Keep the
            # portable index small, even for many large warehouses.
            row["map_history"] = records("map_index")
            row["room_scans"] = records("scan_index")
            row["modules"] = records("module")
    return rows


def _all_inventories(export):
    from .database import maintenance_scope
    rows = []
    for warehouse in fetchall("SELECT id FROM warehouses ORDER BY id"):
        with maintenance_scope(warehouse["id"]):
            rows.extend(dict(item, warehouse_id=warehouse["id"]) for item in export())
    return rows


def _json(data):
    def serialize(value):
        if isinstance(value, datetime):
            return value.isoformat()
        raise TypeError(type(value).__name__)
    return json.dumps(data, ensure_ascii=False, indent=2, default=serialize)


def pg_columns(conn, table):
    # Old installations may have added columns in a different order.
    return sorted(col["name"] for col in inspect(conn).get_columns(table))


def _write_postgres(zf, conn):
    counts = {}
    with conn.connection.driver_connection.cursor() as cur:
        for table in TABLES:
            statement = sql.SQL("COPY {} ({}) TO STDOUT WITH (FORMAT CSV, HEADER, ENCODING 'UTF8')").format(
                sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, pg_columns(conn, table)))
            )
            with zf.open(f"database/postgresql/{table}.csv", "w", force_zip64=True) as out:
                with cur.copy(statement) as stream:
                    for chunk in stream:
                        out.write(chunk)
            counts[table] = cur.rowcount
    return counts


def _write_sqlite(zf, conn):
    # The online API includes committed WAL pages and uses the actual engine path.
    with TemporaryDirectory() as work:
        snapshot = Path(work) / "store_organizer.sqlite3"
        with closing(sqlite3.connect(snapshot)) as target:
            conn.connection.driver_connection.backup(target)
            # Do not restore login authority from an old snapshot. PostgreSQL uses an explicit allowlist.
            target.execute("PRAGMA secure_delete=ON")
            target.execute("DELETE FROM device_logins")
            target.commit()
            if target.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise RuntimeError(tr("Verifica del backup SQLite fallita."))
        zf.write(snapshot, "database/store_organizer.sqlite3")


def backup_dir():
    data = project_path(os.getenv("STORE_ORGANIZER_DATA_DIR", "data")).resolve()
    uploads = project_path(os.getenv("SO_UPLOAD_DIR", "uploads")).resolve()
    path = project_path(os.getenv("SO_BACKUP_DIR") or str(data / ".backups")).resolve()
    if any(root.is_relative_to(path) for root in (data, uploads)) or path.is_relative_to(uploads):
        raise ValueError(tr("Configurare una directory riservata ai backup."))
    return path


def _add_files(zf, directory, prefix, excluded, hashes):
    if not directory.is_dir() or directory.is_symlink():
        return
    skip = backup_dir()
    for path in directory.rglob("*"):
        if (path.resolve().is_relative_to(skip) or ".backups" in path.relative_to(directory).parts
                or path.name.endswith((".so-backup.zip",".so-backup.partial"))):
            continue
        if prefix == "data" and path.relative_to(directory).parts[0] in {".vision",".voice"}:
            continue
        if path.is_symlink() or not path.is_file() or path.resolve() in excluded:
            continue
        relative = path.relative_to(directory)
        name = f"{prefix}/{relative.as_posix()}"
        if prefix == "data" and path.name.lower().endswith((".sqlite3", ".sqlite", ".db", "-wal", "-shm", "-journal")):
            # Snapshot plugin SQLite indexes with committed WAL data, not stale root databases.
            if len(relative.parts) == 1 or path.name.lower().endswith(("-wal", "-shm", "-journal")):
                continue
            with path.open("rb") as source:
                sqlite_file = source.read(16) == b"SQLite format 3\x00"
            if sqlite_file:
                with TemporaryDirectory() as work:
                    snapshot = Path(work) / "index.sqlite"
                    uri = path.absolute().as_uri() + "?mode=ro"
                    with closing(sqlite3.connect(uri, uri=True)) as src, closing(sqlite3.connect(snapshot)) as dst:
                        src.backup(dst)
                        if dst.execute("PRAGMA quick_check").fetchone() != ("ok",):
                            raise ValueError("Indice SQLite non valido.")
                    with snapshot.open("rb") as source:
                        hashes[name] = hashlib.file_digest(source, "sha256").hexdigest()
                    zf.write(snapshot, name)
                continue
        digest = hashlib.sha256()
        with path.open("rb") as source, zf.open(name, "w", force_zip64=True) as dest:
            while chunk := source.read(1024 * 1024):
                dest.write(chunk)
                digest.update(chunk)
        hashes[name] = digest.hexdigest()


def build_full_backup(*, strict=False):
    from . import recovery_bundle
    backend = database_backend()
    manifest = {
        "application": APP_NAME, "version": APP_VERSION, "build": APP_BUILD,
        "creator": APP_CREATOR, "license": APP_LICENSE,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "database_backend": backend,
        "database_format": PG_FORMAT if backend == "postgresql" else "sqlite3",
        "bundle_sha256": {},
        "contents": ["application", "plugins", "spatial", "model-catalog", "knowledge", "database", "data", "uploads", "configuration-export", "users-export",
                     "articles-export", "categories-export", "schema-migrations"],
    }
    buffer = SpooledTemporaryFile(max_size=8 * 1024 * 1024, mode="w+b")
    excluded = set()
    try:
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("database/backend.txt", backend)
            with transaction(snapshot=True) as conn:
                from .database import maintenance_scope
                # Preserve the original single-inventory index for older readers.
                with maintenance_scope(1):
                    recovery_bundle.write_index(zf, manifest)
                documents = fetchall("SELECT * FROM batch_documents ORDER BY id")
                zf.writestr("exports/documents.json", _json(documents))
                zf.writestr("exports/warehouses.json", _json(_warehouse_index()))
                for name, export in (("articles", lambda: _all_inventories(list_articles)),
                                     ("categories", lambda: _all_inventories(list_categories)),
                                     ("configuration", list_config), ("users", list_users),
                                     ("schema_migrations", list_migrations)):
                    zf.writestr(f"exports/{name}.json", _json(export()))
                if backend == "postgresql":
                    manifest["row_counts"] = _write_postgres(zf, conn)
                else:
                    _write_sqlite(zf, conn)
                    if conn.engine.url.database:
                        excluded.add(Path(conn.engine.url.database).resolve())
            data = project_path(os.getenv("STORE_ORGANIZER_DATA_DIR", "data"))
            uploads = project_path(os.getenv("SO_UPLOAD_DIR", "uploads"))
            manifest["file_sha256"] = {}
            recovery_bundle.sources(zf, manifest["bundle_sha256"])
            recovery_bundle.model_files(zf, manifest["bundle_sha256"], excluded)
            _add_files(zf, data, "data", excluded, manifest["file_sha256"])
            _add_files(zf, uploads, "uploads", excluded, manifest["file_sha256"])
            profile = data / ".vision" / "settings.json"
            if profile.is_file() and not profile.is_symlink() and not profile.parent.is_symlink():
                value = profile.read_bytes()
                name = "configuration/vision-settings.json"
                zf.writestr(name, value)
                manifest["file_sha256"][name] = hashlib.sha256(value).hexdigest()
            if strict:
                from .restore_files import _check_references
                _check_references(zf, manifest["file_sha256"], json.loads(zf.read("exports/articles.json")))
            for doc in documents if strict else []:
                name = f"uploads/batches/{doc['batch_id']}/{doc['stored_filename']}"
                if name not in manifest["file_sha256"] or zf.getinfo(name).file_size != doc["size_bytes"]:
                    raise ValueError(tr("Documento mancante o modificato durante la copia."))
            zf.writestr("manifest.json", _json(manifest))
        buffer.seek(0)
        return buffer
    except Exception:
        buffer.close()
        raise
