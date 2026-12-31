from io import BytesIO

import cv2
import numpy as np
import pytest

from app import db
from app.catalog import Article


def scene(blank=False):
    image = np.full((440, 780, 3), 236, np.uint8)
    if not blank:
        cv2.rectangle(image, (260, 100), (520, 340), (15, 137, 16), -1)
        cv2.rectangle(image, (320, 150), (460, 270), (232, 232, 232), -1)
        cv2.circle(image, (106, 175), 57, (12, 27, 204), -1)
    return cv2.imencode(".png", image)[1].tobytes()


def test_preview_is_temporary_local_and_focusable(login, monkeypatch, tmp_path):
    client, headers = login()

    def external(*args, **kwargs):
        pytest.fail("No network calls for photo editing")

    monkeypatch.setattr("requests.sessions.Session.request", external)
    original = scene()
    before = list((tmp_path / "uploads").rglob("*"))

    def render(raw=original, **options):
        response = client.post("/api/articles/photo-preview", headers=headers,
                               data=dict(photo=(BytesIO(raw), "image.png"), **options))
        assert response.status_code == 200 and response.mimetype == "image/jpeg"
        assert response.cache_control.no_store
        return (cv2.imdecode(np.frombuffer(response.data, np.uint8), cv2.IMREAD_COLOR),
                response.headers["X-Product-Isolated"] == "1")

    green, isolated = render()
    assert isolated and 240 < green.shape[1] < 340
    assert green[60, 55, 1] > 100 and green[0, 0].min() > 245
    assert green[green.shape[0]//2, green.shape[1]//2].min() > 194
    red, isolated = render(x="0.135", y="0.398", enhance="0")
    assert isolated and 100 < red.shape[1] < 160 and red[55, 55, 2] > 175
    full, isolated = render(cut="0")
    plain, _ = render(cut="0", enhance="0")
    assert not isolated and full.shape == plain.shape == (440, 780, 3)
    assert not np.array_equal(full, plain)
    fallback, isolated = render(scene(blank=True))
    assert not isolated and fallback.shape == full.shape
    assert before == list((tmp_path / "uploads").rglob("*"))


@pytest.mark.parametrize("opts", [{"x": "nan", "y": "0"}, {"x": "1.1", "y": "0"}, {"x": "0"}, {}])
def test_preview_validation(login, opts):
    client, headers = login()
    path = "/api/articles/photo-preview"
    assert client.post(path).status_code == 400
    raw = scene() if opts else b"<svg/>"
    assert client.post(path, headers=headers, data=dict(
        photo=(BytesIO(raw), "img.jpg"), **opts)).status_code == 400


def test_photo_update_keeps_previous_picture_on_failure(login):
    client, headers = login()
    db.upsert_article(Article("LCD", "Display", image_url="/uploads/article-images/local.jpg"), quantity=5)

    def update(photo):
        return client.post("/articles/LCD/update", headers=headers, data={
            "name": "Monitor", "image_file": (BytesIO(photo), "item.jpg")})

    assert update(b"invalid").status_code == 302
    assert db.get_article("LCD")["image_url"].endswith("local.jpg")
    assert db.get_article("LCD")["name"] == "Display"
    assert update(scene()).status_code == 302
    article = db.get_article("LCD")
    assert article["name"] == "Monitor" and article["quantity"] == 5
    assert client.get(article["image_url"]).data.startswith(b"\xff\xd8")
