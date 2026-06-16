from __future__ import annotations

import json
import os
import zipfile
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

from .database import database_backend
from .db import DB_PATH, list_articles, list_categories, list_config, list_migrations, list_users
from .paths import project_path
from .metadata import APP_BUILD, APP_CREATOR, APP_LICENSE, APP_NAME, APP_VERSION


def build_full_backup() -> BytesIO:
    """Create a full application backup zip in memory."""
    buffer = BytesIO()
    manifest = {
        "application": APP_NAME,
        "version": APP_VERSION,
        "build": APP_BUILD,
        "creator": APP_CREATOR,
        "license": APP_LICENSE,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "database_backend": database_backend(),
        "contents": ["database", "data", "uploads", "configuration-export", "users-export", "articles-export", "categories-export", "schema-migrations"],
    }
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        zf.writestr("exports/articles.json", json.dumps(list_articles(), ensure_ascii=False, indent=2))
        zf.writestr("exports/categories.json", json.dumps(list_categories(), ensure_ascii=False, indent=2))
        zf.writestr("exports/configuration.json", json.dumps(list_config(), ensure_ascii=False, indent=2))
        zf.writestr("exports/users.json", json.dumps(list_users(), ensure_ascii=False, indent=2))
        zf.writestr("exports/schema_migrations.json", json.dumps(list_migrations(), ensure_ascii=False, indent=2))
        zf.writestr("database/backend.txt", database_backend())
        if DB_PATH.exists():
            zf.write(DB_PATH, "database/store_organizer.sqlite3")
        data_dir = DB_PATH.parent
        if data_dir.exists():
            for path in data_dir.rglob("*"):
                if path.is_file() and path.resolve() != DB_PATH.resolve():
                    zf.write(path, f"data/{path.relative_to(data_dir)}")
        upload_dir = project_path(os.getenv("SDR_UPLOAD_DIR", "uploads"))
        if upload_dir.exists():
            for path in upload_dir.rglob("*"):
                if path.is_file():
                    zf.write(path, f"uploads/{path.relative_to(upload_dir)}")
    buffer.seek(0)
    return buffer
