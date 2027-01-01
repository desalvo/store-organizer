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
    known = data.get("known_width")
    if any(type(v) not in (int, float) for v in (baseline, angle, offset)):
        raise ValueError()
    if known is not None and (type(known) not in (int, float) or not 0.1 <= known <= 1000):
        raise ValueError()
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
        if score < 0.80 or delta < 4 or abs(v - 2) > 1 or u == 0:
            continue
        a, b, c = map(float, scores[v, u - 1 : u + 2])
        scores[:, max(0, u - 4) : u + 5] = -1
        if scores.max() >= score - 0.08:
            continue

        # The right patch must also find the original corner in the left frame.
        target = strip[v:v + patch.shape[0], u:u + patch.shape[1]]
        reverse = cv2.matchTemplate(left[y-pad-2:y+pad+3, u:], target, cv2.TM_CCOEFF_NORMED)
        _, _, _, (rx, ry) = cv2.minMaxLoc(reverse)
        if abs(rx - delta) > 1 or ry != 2:
            continue

        # Estimate fractional shift by fitting neighbouring samples in intensity
        # space. A parabolic peak is biased on sharp, high-frequency texture.
        step = 1 if a > c else -1
        start = x - pad + step
        neighbour = left[y-pad:y+pad+1, start:start+patch.shape[1]]
        if neighbour.shape != patch.shape:
            continue
        reference = patch.astype(np.float32)
        gradient = neighbour - reference
        gradient -= gradient.mean()
        norm = float(np.sum(gradient * gradient))
        if norm < 1:
            continue
        fraction = float(np.sum((target - reference) * gradient)) / norm
        if not -0.15 <= fraction <= 0.65:
            continue
        delta += step * max(0, min(fraction, 0.5))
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
    disparity = float(np.median(good[:, 2]))
    spread = float(np.percentile(np.abs(good[:, 2] - disparity), 90))
    if spread > max(0.45, disparity * 0.035):
        raise ValueError()
    scale = baseline / disparity
    if known is not None:
        if abs((x1 - x0) * scale - known) > known * 0.10:
            raise ValueError()
        scale = known / (x1 - x0)
    focal = w / (2 * math.tan(math.radians(angle / 2)))
    dims = [round(v, 3) for v in ((x1 - x0) * scale, offset + focal * scale, (y1 - y0) * scale)]
    if not all(0.1 <= v <= 1000 for v in dims):
        raise ValueError()
    return dict(dimensions=dims, inliers=len(good), matches=len(matches),
                disparity_px=round(disparity, 3), spread_px=round(spread, 3),
                calibrated=known is not None)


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
