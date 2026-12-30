from __future__ import annotations

import os
import pwd
import shutil
import sys
from pathlib import Path

APP_UID = int(os.getenv("APP_UID", "10001"))
APP_GID = int(os.getenv("APP_GID", "10001"))
DATA_DIR = Path(os.getenv("STORE_ORGANIZER_DATA_DIR", "/app/data"))
SEED_DIR = Path(os.getenv("STORE_ORGANIZER_SEED_DIR", "/app/data.seed"))
UPLOAD_DIR = Path(os.getenv("SO_UPLOAD_DIR", os.getenv("STORE_ORGANIZER_UPLOAD_DIR", "/app/uploads")))
DB_PATH = Path(os.getenv("SO_DB_PATH", str(DATA_DIR / "store_organizer.sqlite3")))
CATALOG_PATH = Path(os.getenv("SO_CATALOG_PATH", str(DATA_DIR / "articles.json")))


def _safe_chown(path: Path) -> None:
    if os.geteuid() == 0:
        try:
            os.chown(path, APP_UID, APP_GID, follow_symlinks=False)
        except PermissionError:
            print(f"WARNING: cannot chown {path}; check volume ownership", file=sys.stderr)


def _safe_chmod(path: Path, mode: int) -> None:
    try:
        if not path.is_symlink():
            os.chmod(path, mode)
    except PermissionError:
        print(f"WARNING: cannot chmod {path}; check volume permissions", file=sys.stderr)
    except FileNotFoundError:
        return


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    _safe_chown(path)
    _safe_chmod(path, 0o700)


def _ensure_file(path: Path) -> None:
    _ensure_dir(path.parent)
    if not path.exists():
        path.touch(mode=0o660, exist_ok=True)
    _safe_chown(path)
    _safe_chmod(path, 0o600)


def seed_data_dir() -> None:
    if not SEED_DIR.is_dir():
        return
    _ensure_dir(DATA_DIR)
    for src in SEED_DIR.iterdir():
        dst = DATA_DIR / src.name
        if dst.exists():
            continue
        if src.is_dir():
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)


def prepare_persistent_paths() -> None:
    for base_dir in (DATA_DIR, UPLOAD_DIR):
        _ensure_dir(base_dir)
        for root, dirs, files in os.walk(base_dir):
            root_path = Path(root)
            _safe_chown(root_path)
            _safe_chmod(root_path, 0o700)
            for name in dirs:
                path = root_path / name
                _safe_chown(path)
                _safe_chmod(path, 0o700)
            for name in files:
                path = root_path / name
                _safe_chown(path)
                _safe_chmod(path, 0o600)
    # SQLite must be creatable/writable even when the application is started
    # outside docker-compose with the image default backend.
    if os.getenv("SO_DATABASE_BACKEND", "sqlite").lower() == "sqlite" and not os.getenv("SO_DATABASE_URL", "").strip():
        _ensure_file(DB_PATH)
    # The local catalog lives on the same persistent volume and must be writable
    # when the app refreshes or seeds catalog data.
    _ensure_dir(CATALOG_PATH.parent)
    if CATALOG_PATH.exists():
        _safe_chown(CATALOG_PATH)
        _safe_chmod(CATALOG_PATH, 0o600)


def drop_privileges() -> None:
    if os.geteuid() != 0:
        return
    os.setgroups([])
    os.setgid(APP_GID)
    os.setuid(APP_UID)
    os.environ.setdefault("HOME", pwd.getpwuid(APP_UID).pw_dir)


def verify_writable_paths() -> None:
    for directory in (DATA_DIR, UPLOAD_DIR):
        if not os.access(directory, os.W_OK):
            raise SystemExit(f"Persistent directory is not writable by app user: {directory}")
    if os.getenv("SO_DATABASE_BACKEND", "sqlite").lower() == "sqlite" and not os.getenv("SO_DATABASE_URL", "").strip():
        if DB_PATH.exists() and not os.access(DB_PATH, os.W_OK):
            raise SystemExit(f"SQLite database file is not writable by app user: {DB_PATH}")
        if not os.access(DB_PATH.parent, os.W_OK):
            raise SystemExit(f"SQLite database directory is not writable by app user: {DB_PATH.parent}")


def main() -> None:
    if len(sys.argv) < 2:
        print("No command provided", file=sys.stderr)
        sys.exit(1)
    os.umask(0o077)
    seed_data_dir()
    prepare_persistent_paths()
    drop_privileges()
    verify_writable_paths()
    command = sys.argv[1:]
    executable = shutil.which(command[0]) or command[0]
    if Path(executable).name == "gunicorn":
        from app.vision_process import run
        raise SystemExit(run([executable, *command[1:]]))
    os.execvp(executable, command)  # nosec B606


if __name__ == "__main__":
    main()
