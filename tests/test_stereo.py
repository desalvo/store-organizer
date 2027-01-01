import base64

import numpy as np
import pytest

from app import db
from app.plugins.workshop import store

PATH = "/api/spatial/v1/worker/stereo"


def pair(shift=16):
    rng = np.random.default_rng(42)
    pixels = rng.integers(0, 256, (240, 320), np.uint8)

    def pack(a):
        return base64.b64encode(a.tobytes()).decode()

    return dict(
        width=320,
        height=240,
        wall=[48, 36, 272, 204],
        baseline=0.25,
        fov=90,
        offset=0.5,
        left=pack(pixels),
        right=pack(np.roll(pixels, -shift, axis=1)),
        confirm=True,
    )


def test_stereo_reject_unusable_images(login):
    c, h = login()
    store.change("mapper", "enable", "")
    assert c.post(PATH, headers=h, json=pair()).status_code == 403
    store.change("geometry", "enable", "")
    assert c.post(PATH, headers=h, json=pair()).json["dimensions"] == pytest.approx(
        [3.5, 3, 2.625], abs=0.01
    )
    assert c.get("/api/spatial/v1/map").json["plan"]["rooms"] == []
    for bad in (
        pair(0),
        pair(-10),
        dict(pair(), baseline=-1),
        dict(pair(), left=""),
        dict(pair(), wall=[1]),
    ):
        assert c.post(PATH, headers=h, json=bad).status_code == 422
    assert c.post(PATH, headers=h, json=dict(pair(), confirm=False)).status_code == 400
    assert c.post(PATH, json=pair()).status_code == 400
    db.upsert_user("reader", "Reader", "", "local", "pass")
    other, headers = login("reader", "pass")
    assert other.post(PATH, headers=headers, json=pair()).status_code == 403
