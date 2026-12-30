import hashlib
from types import SimpleNamespace
import zipfile

import pytest
import requests

from app import backup, vision as v, vision_process as worker


def change(action, **fields):
    v.configure(dict(action=action, revision=v.config()["revision"], **fields))


@pytest.mark.parametrize("provider", ["ollama", "claude", "openai", "stratotensor", "compatible"])
def test_adapter(monkeypatch, provider):
    monkeypatch.setenv("SECRET_KEY", "s" * 50)
    key = "temporary-test-token"
    url = "https://local.example" + ("" if provider == "ollama" else "/v1/chat/completions")
    change("provider", provider=provider, url=url, model="test-model", key=key)
    assert key not in (v.home() / "settings.json").read_text()
    assert v.enabled()

    def send(session, address, json, headers, timeout, allow_redirects):
        assert address == v.CLOUD.get(provider, "https://local.example/v1/chat/completions")
        assert not session.trust_env and not allow_redirects
        assert timeout == (3, 120) and json["model"] == "test-model"
        parts = json["messages"][0]["content"]
        assert len(parts) == 3
        answer = '{"model":"F4"}'
        if provider == "claude":
            assert headers["x-api-key"] == key and parts[1]["source"]["data"] == "a"
            output = {"content": [{"type": "text", "text": answer}]}
        else:
            assert headers["Authorization"] == "Bearer " + key
            assert parts[2]["image_url"]["url"] == "data:image/jpeg;base64,b"
            output = {"choices": [{"message": {"content": answer}}]}
        return SimpleNamespace(status_code=200, json=lambda: output)

    monkeypatch.setattr(requests.Session, "post", send)
    assert v.analyze(["a", "b"]) == {"model": "F4"}
    monkeypatch.setenv("SECRET_KEY", "t" * 50)
    with pytest.raises(ValueError):
        v.connection()
    if provider not in v.CLOUD:
        change("provider", provider=provider, url="https://other.example/v1/chat/completions", model="other")
        assert not v.connection()[2]
    change("forget", provider=provider)
    assert not v.enabled() and not v.config()["profiles"]


def test_admin(login, app, monkeypatch):
    client, headers = login()
    monkeypatch.setenv("SECRET_KEY", "s" * 50)
    url = "/admin/vision"
    assert app.test_client().get(url).status_code != 200
    assert client.post(url, data={"action": "stop"}).status_code in (400, 403)
    assert client.get(url).status_code == 200
    worker.publish(v.config(), "idle", token="internal-secret")
    assert b"internal-secret" not in client.get(url + "/status").data
    data = dict(action="provider", provider="claude", model="test-model", key="fake-api-secret", revision="")
    assert client.post(url, headers=headers, data=data).status_code == 302
    assert v.config()["provider"] == "claude"
    assert b"fake-api-secret" not in client.get(url).data
    assert client.post("/api/articles/recognize", headers=headers, data={"vision": "1"}).status_code == 409
    with app.app_context(), backup.build_full_backup() as buf, zipfile.ZipFile(buf) as archive:
        assert not any(".vision/" in name for name in archive.namelist())
        assert not any(b"fake-api-secret" in archive.read(name) for name in archive.namelist())


def test_config_validation(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "x" * 40)
    for url in ("http://example.org", "https://user:pw@example.org", "https://169.254.169.254",
                "https://server/?key=test", "https://example.org/#fragment", "file:///etc/hosts"):
        with pytest.raises(ValueError):
            change("provider", provider="ollama", model="x", key="test", url=url)
    with pytest.raises(ValueError):
        change("install")
    worker.publish(v.config(), "idle")
    for args in ({"threads": 0}, {"ram": 1}, {"variant": "bad"}):
        with pytest.raises(ValueError):
            change("install", **args)
    change("install")
    with pytest.raises(ValueError):
        v.configure(dict(action="stop", revision=""))
    assert not v.enabled()
    worker.publish(v.config(), "ready", token="test")
    assert v.enabled() and v.connection()[0] == v.LOCAL_URL
    with pytest.raises(ValueError):
        change("remove")
    change("stop")
    assert not v.enabled()


def test_weights(monkeypatch):
    raw = b"qwen"
    blobs = {k: (k, k + ".gguf", len(raw), hashlib.sha256(raw).hexdigest()) for k in v.FILES}
    monkeypatch.setattr(v, "FILES", blobs)
    cfg = v.config()
    folder = v.models()
    with monkeypatch.context() as m:
        m.setattr(worker.shutil, "disk_usage", lambda _: SimpleNamespace(free=v.RESERVE))
        with pytest.raises(worker.Fault, match="Spazio"):
            worker.provision(cfg, lambda: False)

    class Stream:
        url = v.BASE

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def raise_for_status(self):
            pass

        def iter_content(self, size):
            yield raw

    monkeypatch.setattr(worker.requests, "get", lambda *a, **k: Stream())
    model = folder / "q4.gguf"
    model.write_bytes(b"old")
    raw = b"oops"
    with pytest.raises(worker.Fault, match="Impronta"):
        worker.provision(cfg, lambda: False)
    assert model.read_bytes() == b"old" and not list(folder.glob("*.part"))
    raw = b"qwen"
    with pytest.raises(worker.Cancelled):
        worker.download(cfg, blobs["q4"], lambda: True, 0, 4)
    assert not list(folder.glob("*.part"))
    worker.provision(cfg, lambda: False)
    assert model.read_bytes() == raw
    monkeypatch.setattr(worker.requests, "get", lambda *a, **k: pytest.fail("unnecessary download"))
    worker.provision(cfg, lambda: False)
    keep = folder / "inventory.json"
    keep.write_text("[]")
    worker.remove_files(cfg)
    assert keep.exists() and not list(folder.glob("*.gguf"))
