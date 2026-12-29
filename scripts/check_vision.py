"""Run an opt-in two-photo test through Flask and a real local vision server."""
import io
import os
from pathlib import Path
import re
import secrets
from tempfile import TemporaryDirectory
import time
from urllib.parse import urlsplit

import cv2
import numpy as np

from app import create_app, db


def label(lines):
    image = np.full((300, 704), 255, np.uint8)
    for i, line in enumerate(lines):
        cv2.putText(image, line, (28, 98 + 110 * i), cv2.FONT_HERSHEY_SIMPLEX, 1.65, 0, 3, cv2.LINE_AA)
    return cv2.imencode(".png", image)[1].tobytes()


def check():
    url = urlsplit(os.environ["SO_LABEL_VISION_URL"])
    if url.hostname != "127.0.0.1" or url.scheme != "http":
        raise RuntimeError("Run this integration test on a loopback service only")
    os.environ["NO_PROXY"] = os.environ["no_proxy"] = "127.0.0.1"
    with TemporaryDirectory() as work:
        for variable in ("SO_DATABASE_URL", "SO_POSTGRES_URL", "SO_DISABLE_CSRF", "SO_SEED_SAMPLE_ARTICLES"):
            os.environ.pop(variable, None)
        password = secrets.token_hex(24)
        os.environ.update(SO_DATABASE_BACKEND="sqlite", SO_DB_PATH=str(Path(work) / "store.db"),
                          SO_UPLOAD_DIR=str(Path(work) / "uploads"), STORE_ORGANIZER_DATA_DIR=work,
                          ADMIN_USERNAME="admin", ADMIN_INITIAL_PASSWORD=password, SECRET_KEY=secrets.token_hex(32))
        app = create_app()
        app.testing = True
        client = app.test_client()
        html = client.get("/login").get_data(as_text=True)
        csrf = re.search('name="csrf_token" value="([^"]+)"', html)[1]
        login = client.post("/login", data=dict(username="admin", password=password, csrf_token=csrf))
        assert login.status_code == 302
        html = client.get("/").get_data(as_text=True)
        csrf = re.search('name="csrf-token" content="([^"]+)"', html)[1]
        front = label(["Brand: NOVA", "Product: SWITCH"])
        back = label(["Model: AX700", "SKU: ZX457"])

        def read(consent):
            files = [(io.BytesIO(front), "front.png"), (io.BytesIO(back), "back.png")]
            result = client.post("/api/articles/recognize", headers={"X-CSRFToken": csrf},
                                 data={"photos": files, "vision": str(int(consent))})
            assert result.status_code == 200 and result.cache_control.no_store
            assert not db.list_articles() and not (Path(work) / "uploads").exists()
            return result.json

        local = read(False)
        assert local["vision_status"] == "not_requested"
        start = time.monotonic()
        result = read(True)
        assert result["vision_status"] == "ok", result["vision_status"]
        values = {k: v.upper().replace(" ", "") for k, v in result["vision_proposals"].items()}
        assert values.get("brand") == "NOVA", "Brand on the first image was missed by the vision service"
        assert values.get("model") == "AX700" or values.get("barcode") == "ZX457", "Second image missed"
        assert result["fields"].get("barcode") == local["fields"].get("barcode") == "ZX457"
        print(f"Real vision OK on two images in {time.monotonic()-start:.1f}s. "
              "Brand and second label verified. No stock or image written.")


if __name__ == "__main__":
    check()
