"""Conservative EAN-13 fallback for defocused labels.

Fit the printed modules to a blurred intensity profile. Never use a checksum
to repair a digit. Each accepted row has to decode and validate on its own.
"""
from functools import lru_cache

import cv2
import numpy as np

from .code_utils import is_valid_gtin

# EAN-13 left/odd patterns. The even set is the reversed complement.
_ODD = ("0001101", "0011001", "0010011", "0111101", "0100011",
        "0110001", "0101111", "0111011", "0110111", "0001011")
_PARITY = ("LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG",
           "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL")


def _normalize(rows):
    centered = rows - rows.mean(axis=-1, keepdims=True)
    return centered / np.maximum(np.linalg.norm(centered, axis=-1, keepdims=True), 1e-6)


@lru_cache(maxsize=2)
def _templates(sigma):
    odd = np.array([list(code) for code in _ODD], dtype=np.float32)
    patterns = np.vstack((odd, 1 - odd[:, ::-1]))
    # Extend each digit by the known boundary transitions of its neighbours.
    edges = np.tile(np.array([0, 1], dtype=np.float32), (20, 1))
    padded = np.hstack((edges, patterns, edges))
    return _normalize(cv2.GaussianBlur(padded, (7, 1), sigma)[:, 2:9])


def _regions(gray):
    """Bound the work to two likely bands of parallel bars. Try both orientations."""
    sample = cv2.resize(gray, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
    dx = cv2.convertScaleAbs(cv2.Sobel(sample, cv2.CV_16S, 1, 0))
    dy = cv2.convertScaleAbs(cv2.Sobel(sample, cv2.CV_16S, 0, 1))
    regions = []
    kernel = np.ones((4, 16), np.uint8)
    for image, along, across in ((gray, dx, dy), (gray.T, dy.T, dx.T)):
        edge = cv2.subtract(cv2.blur(along, (16, 9)), cv2.blur(across, (16, 9)))
        mask = cv2.threshold(edge, max(14, .32 * edge.max()), 255, cv2.THRESH_BINARY)[1]
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        contours = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]
        for c in sorted(contours, key=cv2.contourArea, reverse=True)[:3]:
            area = cv2.contourArea(c)
            if area < 700:
                continue
            (x, y), (w, h), angle = cv2.minAreaRect(c)
            if abs(angle) > 45:
                angle += -90 if angle > 0 else 90
                w, h = h, w
            if w < 90 or h < 16 or area < .42 * w * h:
                continue
            regions.append((area, image, x, y, w, h, angle))
    for _, image, x, y, w, h, angle in sorted(regions, key=lambda r: r[0], reverse=True)[:2]:
        # Map half-scale coordinates back to the full frame. Include quiet zones.
        matrix = cv2.getRotationMatrix2D((2 * x, 2 * y), angle, 1)
        matrix[:, 2] += (round(1.3 * w) - 2 * x, round(.8 * h) - 2 * y)
        yield cv2.warpAffine(image, matrix, (round(w * 2.6), round(h * 1.6)),
                             borderMode=cv2.BORDER_REPLICATE)


def _guard(values):
    """Find the initial 101 guard by contrast with the adjacent quiet zone."""
    width = len(values)
    positions = np.arange(int(width * .04), int(width * .24))
    offsets = np.arange(-4, 4) * width / 128
    samples = np.interp(positions[:, None] + offsets, np.arange(width), values)
    white = samples[:, :4]
    contrast = white.mean(1) - samples[:, 4:7].mean(1)
    score = (contrast + .7 * (samples[:, 5] - .5 * (samples[:, 4] + samples[:, 6]))
             + .25 * (samples[:, 7] - samples[:, 6]) - .9 * white.std(1))
    index = score.argmax()
    return positions[index] if contrast[index] > 14 else None


# A small grid of sub-module endpoint offsets and perspective corrections.
_AXIS = np.arange(95) / 94
_SHIFTS = np.array([a * (1 - _AXIS) + b * _AXIS + c * 4 * _AXIS * (1 - _AXIS)
                    for a in (-.25, 0, .25) for b in (-.25, 0, .25) for c in (-.8, -.4, 0, .4, .8)])


_WIDE = np.array([a * (1 - _AXIS) + b * _AXIS + c * 4 * _AXIS * (1 - _AXIS)
                  for a in (-.6, -.3, 0, .3, .6) for b in (-.6, -.3, 0, .3, .6)
                  for c in np.arange(-1.6, 1.7, .32)])


def _profile(values, shifts):
    start, end = _guard(values), _guard(values[::-1])
    if start is None or end is None:
        return
    span = len(values) - 1 - end - start
    if span < 188:
        return
    x = start + span * (_AXIS + shifts / 94)
    bars = -np.interp(x, np.arange(len(values)), values).astype(np.float32)
    for profiles in (bars, bars[:, ::-1]):
        left = _normalize(profiles[:, 3:45].reshape(-1, 6, 7))
        right = _normalize(-profiles[:, 50:92].reshape(-1, 6, 7))
        for sigma in (.6, .9):
            template = _templates(sigma)
            lfit, rfit = left @ template.T, right @ template[:10].T
            scores = np.column_stack((lfit.max(-1), rfit.max(-1)))
            best = scores.mean(1).argmax()
            if scores[best].mean() < .95 or scores[best].min() < .84:
                continue
            digits = lfit[best].argmax(1)
            parity = "".join("LG"[d // 10] for d in digits)
            if parity not in _PARITY:
                continue
            tail = "".join(str(d % 10) for d in [*digits, *rfit[best].argmax(1)])
            code = str(_PARITY.index(parity)) + tail
            if is_valid_gtin(code):
                yield code


def recover(gray):
    """Return only readings corroborated in three separate horizontal strips."""
    if min(gray.shape) < 100 or max(gray.shape) < 220:
        return []
    bands = list(_regions(gray))
    for shifts in (_SHIFTS, _WIDE):
        found = set()
        for band in bands:
            found.update(_consensus(band, shifts))
        if found:
            return sorted(found)
    return []


def _consensus(band, shifts):
    # Every strip has one vote, regardless of how many template fits agree.
    votes = {}
    h = len(band)
    radius = min(3, h // 36)
    for y in np.linspace(.1 * h, .9 * h, 13).astype(int):
        values = band[y - radius:y + radius + 1].mean(axis=0)
        for code in set(_profile(values, shifts)):
            votes[code] = votes.get(code, 0) + 1
    return [code for code, count in votes.items() if count >= 3]
