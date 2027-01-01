"""Verify and stage a trusted Store Organizer backup outside live storage."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import zipfile
from contextlib import closing
from pathlib import Path, PurePosixPath

from .backup import PG_FORMAT, compatible_tables
from .metadata import APP_NAME

SQLITE_FILE = "database/store_organizer.sqlite3"


def _verify_sqlite(path, articles):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as conn:
        if conn.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("Database SQLite danneggiato.")
        fields = {r[1] for r in conn.execute("PRAGMA table_info(articles)")}
        query = ("SELECT warehouse_id, barcode, quantity FROM articles" if "warehouse_id" in fields
                 else "SELECT 1, barcode, quantity FROM articles")
        actual = {(w, code): qty for w, code, qty in conn.execute(query)}
        expected = {(a.get("warehouse_id", 1), a["barcode"]): a["quantity"] for a in articles}
        if len(articles) != len(actual) or actual != expected:
            raise ValueError("Le giacenze SQLite non corrispondono all’esportazione.")


def _members(zf):
    names = set()
    for entry in zf.infolist():
        name = entry.filename
        path = PurePosixPath(name)
        if (not path.parts or path.is_absolute() or ".." in path.parts or str(path) != name
                or "\\" in name or ":" in name or name in names):
            raise ValueError("Percorso non valido o duplicato nel backup.")
        names.add(name)
    return names


def _check_references(zf, files, articles):
    for article in articles:
        for batch in article["batches"]:
            for doc in batch["documents"]:
                name = f"uploads/batches/{batch['id']}/{doc['stored_filename']}"
                if name not in files or zf.getinfo(name).file_size != doc["size_bytes"]:
                    raise ValueError(f"Allegato assente o incompleto per il lotto {batch['id']}.")
        for image in [article.get("image_url") or "", *(article.get("shared") or {}).get("photos", [])]:
            if image.startswith("/uploads/article-images/"):
                name = "uploads/article_images/" + image.rsplit("/", 1)[-1]
                if name not in files:
                    raise ValueError(f"Foto mancante per {article['barcode']}.")


def stage_backup(archive, destination):
    """Write only into a newly created directory, leaving configured stores untouched."""
    target = Path(destination).absolute()
    with zipfile.ZipFile(archive) as zf:
        names = _members(zf)
        manifest = json.loads(zf.read("manifest.json"))
        if manifest.get("application") != APP_NAME:
            raise ValueError("Backup di un’altra applicazione.")
        backend = manifest.get("database_backend")
        if backend == "postgresql" and manifest.get("database_format") == PG_FORMAT:
            tables = set(manifest.get("row_counts", {}))
            if not compatible_tables(tables):
                raise ValueError("Inventario tabelle non valido.")
            required = {f"database/postgresql/{table}.csv" for table in tables}
        elif backend == "sqlite" and manifest.get("database_format") == "sqlite3":
            required = {SQLITE_FILE}
        else:
            raise ValueError("Formato database non supportato.")
        if not required <= names or zf.testzip() is not None:
            raise ValueError("Backup incompleto o danneggiato.")
        articles = json.loads(zf.read("exports/articles.json"))
        files = {name for name in names if name.startswith(("uploads/", "data/"))}
        profile = "configuration/vision-settings.json"
        if profile in names:
            files.add(profile)
        if "exports/documents.json" in names:
            for doc in json.loads(zf.read("exports/documents.json")):
                name = f"uploads/batches/{doc['batch_id']}/{doc['stored_filename']}"
                if name not in files or zf.getinfo(name).file_size != doc["size_bytes"]:
                    raise ValueError("Allegato assente o incompleto nell’archivio documentale.")
        hashes = manifest.get("file_sha256")
        if hashes is not None and set(hashes) != files:
            raise ValueError("Inventario dei file incompleto.")
        from .recovery_bundle import bundle_inventory
        bundle = bundle_inventory(names, manifest)
        if bundle and hashes is None:
            raise ValueError("Mancano le impronte del backup.")
        _check_references(zf, files, articles)
        target.mkdir(mode=0o700)
        try:
            for folder in ("data", "uploads"):
                (target / folder).mkdir()
            for name in sorted(files | set(bundle) | ({SQLITE_FILE} if backend == "sqlite" else set())):
                out = target / ("data/.vision/settings.json" if name == profile else name)
                out.parent.mkdir(parents=True, exist_ok=True)
                digest = hashlib.sha256()
                with zf.open(name) as source, out.open("xb") as dest:
                    while chunk := source.read(1024 * 1024):
                        dest.write(chunk)
                        digest.update(chunk)
                if name == profile or name.startswith(("data/.voice/", "data/.vision/")):
                    out.chmod(0o600)
                if name in bundle and digest.hexdigest() != bundle[name]:
                    raise ValueError("Verifica del pacchetto applicativo fallita.")
                if hashes is not None and name in files and digest.hexdigest() != hashes[name]:
                    raise ValueError("Verifica SHA-256 dei file fallita.")
            if bundle:
                models = json.loads((target / "exports/models.json").read_text())
                if not isinstance(models, dict):
                    raise ValueError("Inventario modelli non valido.")
                if models:
                    from .model_recovery import QUEUE
                    queue = target / "data/.vision" / QUEUE
                    queue.parent.mkdir(parents=True, exist_ok=True)
                    with queue.open("x") as stream:
                        json.dump(dict(status="pending", models=models), stream)
                    queue.chmod(0o600)
            if backend == "sqlite":
                _verify_sqlite(target / SQLITE_FILE, articles)
        except BaseException:
            shutil.rmtree(target)
            raise
    return dict(backend=backend, articles=len(articles), files=len(files), sha256=hashes is not None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    parser.add_argument("destination")
    options = parser.parse_args()
    print(stage_backup(options.archive, options.destination))
