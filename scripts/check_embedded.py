"""Exercise the actual packaged server, on disposable CI volumes only."""
import os
import re
import sys
import time

import requests

from app import vision as v
from scripts.check_vision import label


def check(mode):
    base = "http://127.0.0.1:8000"
    session = requests.Session()
    session.trust_env = False
    for _ in range(90):
        try:
            page = session.get(base + "/login", timeout=5)
            if page.status_code == 200:
                break
        except requests.RequestException:
            pass
        time.sleep(1)
    else:
        raise RuntimeError("Login unavailable")
    csrf = re.search('name="csrf_token" value="([^"]+)"', page.text)[1]
    result = session.post(base + "/login", timeout=15, data=dict(username="admin",
                          password=os.environ["ADMIN_INITIAL_PASSWORD"], csrf_token=csrf))
    csrf = re.search('name="csrf-token" content="([^"]+)"', result.text)[1]
    headers = {"X-CSRFToken": csrf}
    admin = base + "/admin/vision"

    def action(op, **fields):
        revision = v.config()["revision"]
        response = session.post(admin, headers=headers, timeout=30, allow_redirects=False,
                                data=dict(action=op, revision=revision, **fields))
        assert response.status_code == 302 and revision != v.config()["revision"], op

    def wait(phase, timeout=180):
        deadline = time.monotonic() + timeout
        last = None
        while time.monotonic() < deadline:
            status = session.get(admin + "/status", timeout=10).json()
            assert "token" not in status
            marker = (status["phase"], status["progress"] // 20)
            if marker != last:
                print(marker, status["detail"], flush=True)
                last = marker
            if v.status().get("revision") == v.config()["revision"]:
                assert status["phase"] != "error", status["detail"]
                if status["phase"] == phase and status["enabled"] == (phase == "ready"):
                    return status
            time.sleep(1)
        raise RuntimeError("Timeout waiting for " + phase)

    if mode == "install":
        wait("idle")
        action("install", variant="q4")
        assert wait("ready", 600)["installed"] == ["q4"]
        assert session.post(v.LOCAL_URL, json={}, timeout=10).status_code == 401
        start = time.monotonic()
        photos = [("photos", ("front.png", label(["Brand: NOVA", "Product: SWITCH"]), "image/png")),
                  ("photos", ("back.png", label(["Model: AX700", "SKU: ZX457"]), "image/png"))]
        read = session.post(base + "/api/articles/recognize", timeout=240, files=photos, headers=headers,
                            data={"vision": "1", "vision_revision": v.config()["revision"]})
        assert read.status_code == 200 and "no-store" in read.headers["Cache-Control"]
        result = read.json()
        assert result["vision_status"] == "ok", result["vision_status"]
        values = {k: val.upper().replace(" ", "") for k, val in result["vision_proposals"].items()}
        assert values.get("brand") == "NOVA"
        assert values.get("model") == "AX700" or values.get("barcode") == "ZX457"
        print(f"Embedded CPU verified both photos in {time.monotonic()-start:.1f}s")
    elif mode == "restart":
        assert wait("ready")["installed"] == ["q4"]
        action("stop")
        assert wait("idle")["installed"] == ["q4"]
        action("start")
        wait("ready")
        action("remove", confirm="1")
        assert not wait("idle")["installed"]
        assert v.config()["provider"] == "off"
        assert not list(v.models().glob("*.gguf"))
        print("Plugin persistence, stop, start and removal verified")
    else:
        raise ValueError("Invalid mode")


if __name__ == "__main__":
    check(sys.argv[1])
