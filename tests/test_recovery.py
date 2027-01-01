"""Cross-version recovery exercises on isolated SQLite files or PostgreSQL schemas."""
import io
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from app import create_app, db
from app.backup import build_full_backup
from app.catalog import Article
from app.restore_files import stage_backup
from app.restore_postgres import restore_postgres


def test_recovery_does_not_replace_destination(app, tmp_path):
    target = tmp_path / "existing"
    target.mkdir()
    original = target / "original"
    original.write_bytes(b"untouched")
    with build_full_backup() as archive, pytest.raises(FileExistsError):
        stage_backup(archive, target)
    assert original.read_bytes() == b"untouched"


@pytest.mark.parametrize("damage", ["path", "content", "missing", "photo"])
def test_reject_incomplete_or_unsafe_files(app, tmp_path, damage):
    db.upsert_article(Article("P01", "Foto", image_url="/uploads/article-images/p.jpg"))
    directory = tmp_path / "uploads" / "article_images"
    directory.mkdir(parents=True)
    (directory / "p.jpg").write_bytes(b"photo")
    output = io.BytesIO()
    with build_full_backup() as archive, zipfile.ZipFile(archive) as src, zipfile.ZipFile(output, "w") as out:
        for name in src.namelist():
            if name.endswith("/p.jpg") and damage in ("missing", "photo"):
                continue
            data = src.read(name)
            if name.endswith("/p.jpg") and damage == "content":
                data = b"other"
            if damage == "photo" and name == "manifest.json":
                import json
                manifest = json.loads(data)
                del manifest["file_sha256"]
                data = json.dumps(manifest)
            out.writestr(name, data)
        if damage == "path":
            out.writestr("data/../../escaped", b"no")
    with pytest.raises(ValueError):
        stage_backup(output, tmp_path / "restore")
    assert not (tmp_path / "restore").exists() and not (tmp_path / "escaped").exists()


def test_restore_attachment_bytes(app, tmp_path):
    db.upsert_article(Article("02", "Switch"))
    batch = db.create_article_batch("02", 3)
    db.add_batch_document(batch["id"], "doc.pdf", "doc.pdf", "application/pdf", 3)
    with build_full_backup() as archive, pytest.raises(ValueError, match="Allegato"):
        stage_backup(archive, tmp_path / "lost")
    relative = Path("uploads") / "batches" / str(batch["id"]) / "doc.pdf"
    (tmp_path / relative.parent).mkdir(parents=True)
    (tmp_path / relative).write_bytes(b"abc")
    with build_full_backup() as archive:
        result = stage_backup(archive, tmp_path / "restored")
    assert result["sha256"] and result["articles"] == result["files"] == 1
    assert (tmp_path / "restored" / relative).read_bytes() == b"abc"


LEGACY = """
import os
from pathlib import Path
from app import create_app, db
from app.catalog import Article
from app.metadata import APP_BUILD

assert APP_BUILD == '2026061605'
create_app()
db.upsert_user('writer', 'Writer', '', 'local', role='writer')
root = Path(os.environ['SO_UPLOAD_DIR'])
(root / 'article_images').mkdir(parents=True)
for i in range(25):
    code = 'LAB' + str(i)
    db.upsert_article(Article(code, 'Articolo ' + str(i), category='Cat ' + str(i%4),
                              image_url='/uploads/article-images/' + code + '.jpg'), quantity=4)
    (root / 'article_images' / (code + '.jpg')).write_bytes((root.parent / 'photo.jpg').read_bytes())
    batch = db.create_article_batch(code, 6, '2026-06-16', 'S' + str(i), 'note', 'LOT' + str(i), '2.99')
    folder = root / 'batches' / str(batch['id'])
    folder.mkdir(parents=True)
    content = (root.parent / 'guide.pdf').read_bytes()
    (folder / 'guide.pdf').write_bytes(content)
    db.add_batch_document(batch['id'], 'manual.pdf', 'guide.pdf', 'application/pdf', len(content))
"""


def test_upgrade_from_june_and_recover_all_files(tmp_path, new_schema, pg_engine, monkeypatch):
    import cv2
    import numpy as np
    # Only use a pinned, trusted tree. Release source archives may omit the Git history.
    root = Path(__file__).resolve().parents[1]
    fixture = os.getenv("SO_LEGACY_ROOT")
    if not fixture:
        pytest.skip("Set SO_LEGACY_ROOT to the checked-out June build as in CI")
    (tmp_path / "guide.pdf").write_bytes((root / "docs/user_guide.pdf").read_bytes())
    assert cv2.imwrite(str(tmp_path / "photo.jpg"), np.full((120, 200, 3), 205, dtype=np.uint8))
    subprocess.run([sys.executable, "-c", LEGACY], cwd=fixture, check=True,
                   env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"})
    create_app()
    initial = db.list_articles()
    assert db.fetchone("SELECT name FROM warehouses WHERE id=1")["name"] == "Default"
    assert db.fetchone("""SELECT 1 FROM warehouse_access a JOIN users u ON a.user_id=u.id
                       WHERE u.username='writer' AND a.warehouse_id=1""")
    assert len(initial) == 25 and sum(a["quantity"] for a in initial) == 250
    assert sum(len(a["batches"]) for a in initial) == 50
    target = tmp_path / "recovery"
    with build_full_backup() as archive:
        result = stage_backup(archive, target)
        assert result["files"] == 50 and result["articles"] == 25
        if pg_engine is None:
            monkeypatch.setenv("SO_DB_PATH", str(target / "database/store_organizer.sqlite3"))
        else:
            monkeypatch.setenv("SO_DATABASE_URL", new_schema())
            restore_postgres(archive)
    monkeypatch.setenv("SO_UPLOAD_DIR", str(target / "uploads"))
    create_app()
    assert db.list_articles() == initial and len(db.list_users()) == 2
    for original in (tmp_path / "uploads").rglob("*"):
        if original.is_file():
            assert (target / original.relative_to(tmp_path)).read_bytes() == original.read_bytes()
