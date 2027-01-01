"""Spatial APIs, same-container worker, and full restore including disabled modules."""

import copy
import hashlib
import json
import sqlite3
import threading
import struct
import zipfile

import pytest

from app import db, locations, vision, model_recovery
from app.backup import build_full_backup
from app.catalog import Article
from app.plugins import registry
from app.plugins.workshop import store, voice
from app.restore_files import stage_backup
from app.restore_postgres import restore_postgres

API = "/api/spatial/v1/"


@pytest.fixture
def site(login):
    c, h = login()
    assert c.get(API + "capabilities").status_code == 403
    for name in ("ar", "mapper", "geometry"):
        store.change(name, "enable", "")
    a, b = [locations.save(locations.fields(name, "A"))["uid"] for name in ("Rack", "Lab")]
    db.upsert_article(Article("P2", "Optical module"))
    batch = db.create_article_batch("P2", 4, location_id=a)
    rooms = [
        dict(
            id=str(n),
            building="A",
            floor=str(n),
            elevation=n * 3.2,
            name="Lab",
            width=4,
            height=3,
            depth=7,
            x=0,
            z=0,
            shelves=[dict(name="S", x=0, z=0, width=2, depth=0.6, height=2, levels=4)],
            anchors=[dict(uid=uid, x=1, y=1, z=0.6)],
        )
        for n, uid in [(-1, a), (0, b)]
    ]
    return c, h, a, b, batch, dict(version=1, units="m", rooms=rooms)


def test_stock_by_qr_and_permissions(site, login):
    c, h, a, b, _, plan = site
    assert "camera=(self)" in c.get("/work/ar").headers["Permissions-Policy"]
    assert "camera=()" in c.get("/work/mapper").headers["Permissions-Policy"]
    store.change("voice", "enable", "")
    assert "microphone=(self)" in c.get("/work/ar").headers["Permissions-Policy"]
    assert c.get(API + "capabilities").json["csrf"] == h["X-CSRFToken"]
    codes = [a, "STORE-ORGANIZER-LOCATION:" + a, f"SOL:{int(a,16)}", "/locations/" + b, "unknown"]
    result = c.post(API + "resolve", headers=h, json=dict(codes=codes)).json["results"]
    assert result[0] == result[1] == result[2] and result[4] is None
    assert result[0]["items"][0]["units"] == 4 and not result[3]["items"]
    for q in ["P2", "optical"]:
        assert c.post(API + "find", headers=h, json=dict(q=q)).json["matches"] == {a: ["P2"]}
    db.execute("UPDATE locations SET legacy_qr=:legacy WHERE uid=:uid", dict(legacy=a, uid=b))
    assert c.post(API + "resolve", headers=h, json=dict(codes=[a])).json["results"] == [None]
    assert c.post(API + "resolve", headers=h, json=dict(codes=[])).status_code == 400
    assert c.post(API + "resolve", json=dict(codes=[b])).status_code == 400
    for role in ["reader", "writer"]:
        db.upsert_user(role, role, "", "local", password=role, role=role, warehouse_ids=[1])
        r, rh = login(role, role)
        assert r.get(API + "map").status_code == 200
        assert (
            r.put(API + "map", headers=rh, json=dict(plan=plan, revision=0, confirm=True)).status_code
            == 403
        )
        assert r.post(API + "worker/glb", headers=rh, json=dict(plan=plan)).status_code == 403
        assert "save-map" not in r.get("/work/mapper").text
    store.change("mapper", "disable", "")
    assert c.get(API + "map").status_code == 403
    assert c.get(API + "locations").status_code == 200
    store.change("ar", "disable", "")
    assert c.get(API + "locations").status_code == 403


def test_floors_and_glb(site):
    c, h, a, b, batch, plan = site
    payload = dict(plan=plan, revision=0, confirm=True)
    assert c.put(API + "map", json=payload).status_code == 400
    assert c.put(API + "map", headers=h, json=dict(payload, confirm=1)).status_code == 400
    assert c.post(API + "preview", headers=h, json=payload).json["plan"] == plan
    assert c.get(API + "map").json["revision"] == 0
    assert c.put(API + "map", headers=h, json=payload).json == dict(revision=1, plan=plan)
    assert c.put(API + "map", headers=h, json=payload).status_code == 409
    assert db.get_article_batch(batch["id"])["location_id"] == a
    response = c.post(API + "worker/glb", headers=h, json=payload)
    assert response.status_code == 200
    raw = response.data
    magic, version, length, size, kind = struct.unpack("<4sIII4s", raw[:20])
    assert (magic, version, length, kind) == (b"glTF", 2, len(raw), b"JSON")
    model = json.loads(raw[20 : 20 + size])
    nodes = model["nodes"]
    assert {node["extras"]["uid"] for node in nodes if "uid" in node.get("extras", {})} == {a, b}
    assert [nodes[i]["translation"][1] for i in nodes[0]["children"]] == [-3.2, 0]
    assert c.post(API + "worker/grid", headers=h, json={}).status_code == 404
    store.change("map", "enable", "")
    store.put("grid", a, dict(room="Lab", x=4, y=1))
    draft = c.post(API + "worker/grid", headers=h, json={}).json["plan"]
    assert draft["rooms"][0]["anchors"][0] == dict(uid=a, x=3.5, y=1, z=0.5)
    store.change("geometry", "remove", "1")
    assert c.post(API + "worker/glb", headers=h, json=payload).status_code == 403
    assert c.get(API + "map").json["plan"] == plan
    locations.remove(b)
    assert c.get(API + "map").json["plan"]["rooms"][1]["anchors"] == []


def test_invalid_geometry(site):
    c, h, a, b, _, plan = site
    for group, key, value in [
        (None, "elevation", 0),
        (None, "name", ""),
        (None, "id", "0"),
        (None, "width", False),
        (None, "depth", float("inf")),
        (None, "floor", "0"),
        ("anchors", "uid", b),
        ("anchors", "uid", "bogus"),
        ("anchors", "y", 3.1),
        ("shelves", "width", 5),
        ("shelves", "levels", 0.5),
    ]:
        other = copy.deepcopy(plan)
        row = other["rooms"][0]
        (row[group][0] if group else row)[key] = value
        assert c.post(API + "preview", headers=h, json=dict(plan=other)).status_code == 400, (group, key)
    assert c.post(API + "preview", headers=h, json={"plan": "x" * 524288}).status_code == 413


def test_restore_disabled_plugins_models_documents_and_map(
    site, tmp_path, monkeypatch, pg_engine, new_schema
):
    c, h, a, b, batch, plan = site
    assert (
        c.put(API + "map", headers=h, json=dict(plan=plan, revision=0, confirm=True)).status_code == 200
    )
    store.change("mapper", "remove", "1")
    store.change("ar", "disable", "")
    store.put("settings", "model", "tiny")
    record = registry.catalog()[0]["riordino"]
    registry.change("riordino", "install", record, registry.package(record))
    registry.change("riordino", "enable")
    registry.change("riordino", "disable")
    registry.change("riordino", "remove")
    ident = batch["id"]
    db.add_batch_document(ident, "doc.pdf", "doc.pdf", "application/pdf", 3)
    path = tmp_path / "uploads" / "batches" / str(ident) / "doc.pdf"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"PDF")
    dummy = b"offline-test"
    digest = hashlib.sha256(dummy).hexdigest()
    monkeypatch.setitem(voice.MODELS, "tiny", (len(dummy), digest))
    monkeypatch.setitem(vision.FILES, "q4", ("q4", "q4.gguf", len(dummy), digest))
    monkeypatch.setenv("SO_VISION_MODELS_DIR", str(tmp_path / "models"))
    voice.directory().mkdir(parents=True)
    voice.path("tiny").write_bytes(dummy)
    vision.models().mkdir()
    (vision.models() / "q4.gguf").write_bytes(dummy)
    vision.write("settings.json", {"provider": "off"})
    vision.write("status.json", {"token": "transient"})
    memory = tmp_path / "data" / "knowledge"
    memory.mkdir()
    (memory / "observations.jsonl").write_text('{"code":"P2"}')
    conn = sqlite3.connect(memory / "vectors.sqlite3")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("CREATE TABLE recalls(code TEXT)")
    conn.execute("INSERT INTO recalls VALUES ('P2')")
    conn.commit()
    target = tmp_path / "stage"
    with build_full_backup(strict=True) as archive:
        stage_backup(archive, target)
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
            assert "data/.vision/status.json" not in z.namelist()
        assert (target / "application/app/static/js/scene.js").is_file()
        assert (target / "application/app/plugins/workshop/geometry.py").is_file()
        assert not (target / "data/.vision/models/q4.gguf").exists()
        assert not (target / "data/.voice/ggml-tiny.bin").exists()
        conn.close()
        assert (target / "data/knowledge/observations.jsonl").read_text() == '{"code":"P2"}'
        restored = sqlite3.connect(target / "data/knowledge/vectors.sqlite3")
        assert restored.execute("SELECT code FROM recalls").fetchone() == ("P2",)
        restored.close()
        job = json.loads((target / "data/.vision/recovery.json").read_text())
        assert job["status"] == "pending" and set(job["models"]) == {"voice.tiny", "vision.q4"}
        assert job["models"]["voice.tiny"]["sha256"] == digest
        assert (target / "uploads" / path.relative_to(tmp_path / "uploads")).read_bytes() == b"PDF"
        info = json.loads((target / "exports/plugins.json").read_text())
        assert {"riordino", "work.ar", "work.mapper"} <= set(info["activated"])
        assert info["archived_packages"] == ["riordino@" + record["version"]]
        assert json.loads((target / "exports/spatial.json").read_text())["plan"] == plan
        if pg_engine is None:
            monkeypatch.setenv("SO_DB_PATH", str(target / "database/store_organizer.sqlite3"))
        else:
            monkeypatch.setenv("SO_DATABASE_URL", new_schema())
            restore_postgres(archive)
        assert store.read("spatial", "main") == dict(plan=plan, revision=1)
        assert store.read("module", "mapper") == "missing"
        assert store.read("module", "ar") == "disabled"
        assert store.read("settings", "model") == "tiny"
        assert not registry.installed()
        assert store.records("extension_archive")[info["archived_packages"][0]]["entry"] == record
        assert db.get_article_batch(ident)["documents"][0]["stored_filename"] == "doc.pdf"


def test_offline_model_recovery_and_retry(login, monkeypatch):
    from app import vision_process

    client, headers = login()
    raw = b"local-test-model"
    digest = hashlib.sha256(raw).hexdigest()
    monkeypatch.setitem(voice.MODELS, "tiny", (len(raw), digest))
    monkeypatch.setitem(vision.FILES, "q4", ("q4", "q4.gguf", len(raw), digest))
    entries = {k: model_recovery.catalog()[k][1] for k in ("voice.tiny", "vision.q4")}
    vision.write(model_recovery.QUEUE, dict(status="pending", models=entries))
    event = threading.Event()
    assert model_recovery.recover(event)["status"] == "failed"
    assert "Originali non disponibili" in client.get("/admin/backups").text
    response = client.post(
        "/admin/backups", headers=headers, data=dict(op="recover_models", confirm="1")
    )
    assert response.status_code == 302

    class Reply:
        url = "https://example.invalid/test"

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def raise_for_status(self):
            pass

        def iter_content(self, *args):
            yield raw

    monkeypatch.setattr(vision_process.requests, "get", lambda *a, **kw: Reply())
    assert model_recovery.recover(event)["status"] == "complete"
    assert voice.path("tiny").read_bytes() == raw
    assert (vision.models() / "q4.gguf").read_bytes() == raw
    entries["voice.tiny"]["sha256"] = "outdated"
    vision.write(model_recovery.QUEUE, dict(status="pending", models=entries))
    assert set(model_recovery.recover(event)["models"]) == {"voice.tiny"}
    model_recovery.selected("voice")
    assert vision.read(model_recovery.QUEUE)["status"] == "complete"
