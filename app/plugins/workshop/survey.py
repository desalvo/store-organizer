"""Opt-in rectified stereo. Two grayscale planes in memory, no files or network."""

import base64
import json
import math
import sys


def estimate(data):
    import cv2
    import numpy as np

    cv2.setNumThreads(1)
    w, h = data["width"], data["height"]
    if not (type(w) is type(h) is int and 96 <= min(w, h) <= max(w, h) <= 416):
        raise ValueError()
    baseline, angle, offset = data["baseline"], data["fov"], data["offset"]
    if not (0.03 <= baseline <= 3 and 25 <= angle <= 120 and 0 <= offset <= 50):
        raise ValueError()
    x0, y0, x1, y1 = data["wall"]
    if not (
        all(type(v) is int for v in data["wall"])
        and 0 <= x0 <= x1 - 40 < w - 40
        and 0 <= y0 <= y1 - 40 < h - 40
    ):
        raise ValueError()

    def pixels(key):
        raw = base64.b64decode(data[key], validate=True)
        return np.frombuffer(raw, np.uint8).reshape((h, w))

    left, right = pixels("left"), pixels("right")
    mask = np.zeros_like(left)
    pad = 7
    mask[y0 + pad : y1 - pad, x0 + pad : x1 - pad] = 255
    corners = cv2.goodFeaturesToTrack(left, 180, 0.015, 7, mask=mask)
    if corners is None:
        raise ValueError()
    matches = []
    for x, y in corners.reshape(-1, 2).astype(int):
        # Epipolar search with a two pixel vertical tolerance. Reject repetitive textures.
        if x < pad + 8 or y < pad + 2 or y + pad + 2 >= h:
            continue
        patch = left[y - pad : y + pad + 1, x - pad : x + pad + 1]
        strip = right[y - pad - 2 : y + pad + 3, : x + pad + 1]
        scores = cv2.matchTemplate(strip, patch, cv2.TM_CCOEFF_NORMED)
        _, score, _, (u, v) = cv2.minMaxLoc(scores)
        delta = x - u - pad
        if score < 0.84 or delta < 4 or abs(v - 2) > 1:
            continue
        if u > 0:
            a, b, c = map(float, scores[v, u - 1 : u + 2])
            if 2 * b > a + c:
                delta -= (c - a) / (2 * (2 * b - a - c))
        scores[:, max(0, u - 4) : u + 5] = -1
        if scores.max() < score - 0.08:
            matches.append((x, y, delta))
    if len(matches) < 10 or len(matches) < len(corners) * 0.35:
        raise ValueError()
    pts = np.array(matches)
    disparity = np.median(pts[:, 2])
    good = pts[np.abs(pts[:, 2] - disparity) <= max(1, disparity * 0.05)]
    if (
        len(good) < max(10, 0.7 * len(pts))
        or np.ptp(good[:, 0]) < 0.45 * (x1 - x0)
        or np.ptp(good[:, 1]) < 0.45 * (y1 - y0)
    ):
        raise ValueError()
    scale = baseline / float(np.median(good[:, 2]))
    focal = w / (2 * math.tan(math.radians(angle / 2)))
    dims = [round(v, 3) for v in ((x1 - x0) * scale, offset + focal * scale, (y1 - y0) * scale)]
    if not all(0.1 <= v <= 1000 for v in dims):
        raise ValueError()
    return dict(dimensions=dims, inliers=len(good), matches=len(matches))


if __name__ == "__main__":
    import fcntl
    import resource
    from pathlib import Path

    with Path(__file__).with_name("geometry.py").open("rb") as gate:
        fcntl.flock(gate, fcntl.LOCK_EX | fcntl.LOCK_NB)
        resource.setrlimit(resource.RLIMIT_CPU, (6, 6))
        resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
        try:
            print(json.dumps(estimate(json.loads(sys.stdin.buffer.read(512 * 1024 + 1)))))
        except (ValueError, TypeError, KeyError, OverflowError):
            sys.exit(2)
