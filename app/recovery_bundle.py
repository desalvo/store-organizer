"""Portable application files and persistent plugin assets, independent of activation state."""

import hashlib
import json

from . import model_recovery
from .database import fetchall
from .metadata import APP_VERSION
from .paths import PROJECT_ROOT
from .plugins import languages
from .plugins.manager import PluginManager
from .plugins.workshop.store import read, records


def write_index(zf, manifest):
    """Call within the same DB snapshot as the inventory export."""
    modules = records("module")
    config = {
        r["key"]: json.loads(r["value"])["enabled"]
        for r in fetchall("SELECT key,value FROM app_config WHERE key LIKE 'extensions.%'")
    }
    enabled = [f"work.{k}" for k, v in modules.items() if v == "enabled"]
    providers = {
        p["name"]: ("enabled" if p["enabled"] else "disabled" if p["installed"] else "missing")
        for p in PluginManager().list_plugins()
    }
    locale = languages.settings()
    enabled += ["language." + k for k in locale.active]
    enabled += [k for k, state in providers.items() if state == "enabled"]
    enabled += [k.removeprefix("extensions.") for k, state in config.items() if state]
    archive = records("extension_archive")
    index = dict(
        modules=modules,
        languages=locale.states,
        providers=providers,
        extensions=config,
        archived_packages=list(archive),
        activated=sorted(set(enabled) | set(records("activation"))),
        container="desalvo/store-organizer:" + APP_VERSION,
    )
    state = read("spatial", "main", dict(revision=0, plan=dict(version=1, units="m", rooms=[])))
    for name, obj in [("plugins", index), ("spatial", state)]:
        path = "exports/" + name + ".json"
        data = json.dumps(obj, ensure_ascii=False, indent=2).encode()
        zf.writestr(path, data)
        manifest["bundle_sha256"][path] = hashlib.sha256(data).hexdigest()


def sources(zf, hashes):
    # Only the packaged application, never the deployment tree, .env, runtime, logs or arbitrary paths.
    patterns = (
        "app/**/*.py",
        "app/templates/**/*.html",
        "app/static/**/*",
        "app/plugins/locales/*.json",
        "plugins/*.json",
        "docs/*.pdf",
        "docs/*.md",
        "licenses/*",
        "requirements.txt",
        "docker-entrypoint.py",
        "wsgi.py",
        "Dockerfile",
        "LICENSE",
        "LICENSE-EUPL.md",
        "README.md",
    )
    # Dockerfile copies the seed folder before attaching the restored volumes.
    # The actual active catalog is part of data/, outside the source bundle.
    seed = "application/data/articles.json"
    seed_path = PROJECT_ROOT / "data.seed" / "articles.json"
    value = seed_path.read_bytes() if seed_path.is_file() and not seed_path.is_symlink() else b"[]"
    zf.writestr(seed, value)
    hashes[seed] = hashlib.sha256(value).hexdigest()
    for pattern in patterns:
        for path in sorted(PROJECT_ROOT.glob(pattern)):
            if not path.is_file() or path.is_symlink() or path.resolve() != path:
                continue
            relative = path.relative_to(PROJECT_ROOT)
            if any(part.startswith(".") or part == "__pycache__" for part in relative.parts):
                continue
            name = "application/" + relative.as_posix()
            raw = path.read_bytes()
            hashes[name] = hashlib.sha256(raw).hexdigest()
            zf.writestr(name, raw)


def model_files(zf, hashes, excluded):
    name = "exports/models.json"
    data = json.dumps(model_recovery.inventory(excluded), ensure_ascii=False, indent=2).encode()
    zf.writestr(name, data)
    hashes[name] = hashlib.sha256(data).hexdigest()


def bundle_inventory(names, manifest):
    bundle = manifest.get("bundle_sha256")
    if bundle is None and "application" not in manifest.get("contents", []):
        return {}
    required = {
        "exports/plugins.json",
        "exports/models.json",
        "exports/spatial.json",
        "application/app/metadata.py",
        "application/app/plugins/workshop/spatial.py",
        "application/wsgi.py",
    }
    present = {name for name in names if name.startswith("application/") or name in required}
    if not isinstance(bundle, dict) or not required <= present or set(bundle) != present:
        raise ValueError("Archivio applicativo incompleto.")
    return bundle
