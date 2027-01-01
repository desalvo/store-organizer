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
    db.upsert_user("reader", "Reader", "", "local", "pass", warehouse_ids=[1])
    other, headers = login("reader", "pass")
    assert other.post(PATH, headers=headers, json=pair()).status_code == 403


def fractional_pair(shift):
    data = pair()
    pixels = np.frombuffer(base64.b64decode(data["left"]), np.uint8).reshape((240, 320))
    low = int(shift)
    t = shift - low
    right = (1 - t)*np.roll(pixels, -low, axis=1) + t*np.roll(pixels, -low-1, axis=1)
    data["right"] = base64.b64encode(np.rint(right).astype(np.uint8)).decode()
    return data


@pytest.mark.parametrize("shift", [8.2, 12.25, 16.4, 17.65, 20.8])
def test_subpixel_stereo(shift):
    from app.plugins.workshop.survey import estimate
    data = fractional_pair(shift)
    result = estimate(data)
    assert result["disparity_px"] == pytest.approx(shift, abs=0.01)
    assert result["dimensions"][0] == pytest.approx(56/shift, abs=0.01)
    assert result["spread_px"] < .01 and not result["calibrated"]


def test_known_width_checks_scale_and_rejects_bad_inputs():
    from app.plugins.workshop.survey import estimate
    data = pair()
    result = estimate(dict(data, known_width=3.36))
    assert result["calibrated"] and result["dimensions"] == [3.36, 2.9, 2.52]
    for width in (0, True, 2, 4.5, "3", float("nan")):
        with pytest.raises(ValueError):
            estimate(dict(data, known_width=width))
    flipped = np.frombuffer(base64.b64decode(data["right"]), np.uint8).reshape((240, 320)).copy()
    flipped[120:] = np.roll(flipped[120:], 5, axis=1)
    with pytest.raises(ValueError):
        estimate(dict(data,right=base64.b64encode(flipped).decode()))
