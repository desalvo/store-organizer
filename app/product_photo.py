"""Temporary CPU-only product photo previews. No files or provider calls."""
from __future__ import annotations

import math

from . import labels


def _focus(x, y):
    if x is None and y is None:
        return None
    try:
        coords = float(x), float(y)
        if all(math.isfinite(v) and 0 <= v <= 1 for v in coords):
            return coords
    except (TypeError, ValueError):
        pass
    raise ValueError("Punto di selezione non valido.")


def _component(binary, focus):
    """Select one substantial object, preferring the user's point over the centre."""
    import cv2
    import numpy as np

    h, w = binary.shape
    x, y = focus or (.5, .5)
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best = None
    score = 0
    for contour in contours:
        area = cv2.contourArea(contour) / (h * w)
        if not (.007 if focus else .025) < area < .91:
            continue
        left, top, width, height = cv2.boundingRect(contour)
        if min(width, height) < 9 or (width > .97*w and height > .97*h):
            continue
        distance = cv2.pointPolygonTest(contour, (x*(w-1), y*(h-1)), True)
        if focus and distance < -min(w, h)*.02:
            continue
        weight = area / (1 + 36 * max(0, -distance) / min(w, h))
        if weight > score:
            best, score = contour, weight
    if best is None:
        return None
    return cv2.drawContours(np.zeros_like(binary), [best], -1, 255, cv2.FILLED)


def _mask(image, focus):
    import cv2
    import numpy as np

    small = labels._resize(image, 480)
    h, w = small.shape[:2]
    if min(w, h) < 60:
        return None
    lab = cv2.cvtColor(cv2.GaussianBlur(small, (5, 5), 0), cv2.COLOR_BGR2LAB).astype(np.float32)
    rim = max(2, min(h, w)//50)
    border = np.ones((h, w), bool)
    border[rim:-rim, rim:-rim] = False
    # Distance from the typical background colour, with a noise floor from the rim.
    background = np.median(lab[border], axis=0)
    delta = lab - background
    # Coloured surfaces show wide brightness differences across the same material.
    coloured = np.linalg.norm(background[1:] - 128) > 12
    if coloured:
        delta[:, :, 0] *= .28
    dist = np.linalg.norm(delta, axis=2)
    diff = np.clip(dist, 0, 255).astype(np.uint8)
    otsu, _ = cv2.threshold(diff, 0, 255, cv2.THRESH_OTSU)
    noise = np.percentile(dist[border], 75)
    _, binary = cv2.threshold(diff, max(10, noise * 1.6, otsu * (.87 if coloured else .45)), 255, cv2.THRESH_BINARY)
    if noise > 32 and not focus:
        return None
    size = 3 if coloured else 7
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
    if coloured:
        binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=2)
    elif background[0] > 200:
        # Pale sockets and metal shields often differ from the background only at their rim.
        edges = cv2.Canny(small, 22, 56)
        binary |= cv2.dilate(edges, np.ones((3, 3), np.uint8))
    binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
    seed = _component(binary, focus)
    if seed is None:
        return None
    if coloured and not focus:
        _, _, width, height = cv2.boundingRect(seed)
        if max(width / w, height / h) > .84 or cv2.contourArea(
                cv2.convexHull(cv2.findNonZero(seed))) > 1.48 * np.count_nonzero(seed):
            return None
    mask = np.full((h, w), cv2.GC_BGD, np.uint8)
    mask[cv2.dilate(seed, kernel, iterations=4) > 0] = cv2.GC_PR_BGD
    mask[seed > 0] = cv2.GC_PR_FGD
    mask[border] = cv2.GC_BGD
    if focus:
        x, y = focus
        cv2.circle(mask, (round(x*(w-1)), round(y*(h-1))), 3, cv2.GC_FGD, -1)
    if np.count_nonzero(mask == cv2.GC_PR_FGD) < 10:
        return None
    cv2.grabCut(small, mask, None, None, None, 2, cv2.GC_INIT_WITH_MASK)
    refined = cv2.morphologyEx((mask & 1)*255, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    outline = _component(refined, focus)
    if outline is None or np.count_nonzero(outline) < .5*np.count_nonzero(seed):
        return None
    # Reject fragmented selections with too little evidence inside their boundary.
    inside = cv2.bitwise_and(outline, refined)
    if np.count_nonzero(inside) < .65*np.count_nonzero(outline):
        return None
    # Enclosed bright labels belong to the product. Rejoin narrow gaps in reflective edges.
    if coloured:
        # Keep pale details and suppress shadows that still match the background hue.
        detail = np.linalg.norm(delta[:, :, 1:], axis=2) > 15
        return cv2.bitwise_or(outline, np.where(detail, seed, 0).astype(np.uint8))
    if background[0] > 200:
        return cv2.bitwise_or(outline, seed)
    return outline


def _cutout(image, mask):
    import cv2
    import numpy as np

    h, w = image.shape[:2]
    alpha = cv2.resize(mask, (w, h), interpolation=cv2.INTER_LINEAR)
    x, y, width, height = cv2.boundingRect(alpha)
    region = image[y:y+height, x:x+width]
    matte = cv2.GaussianBlur(alpha[y:y+height, x:x+width], (5, 5), .9)
    result = 255 - ((255-region) * (matte[:, :, None].astype(np.float32)/255)).astype(np.uint8)
    pad = max(6, round(max(width, height)*.06))
    return cv2.copyMakeBorder(result, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(255, 255, 255))


def _enhance(image):
    import cv2

    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    light = lab[:, :, 0]
    contrast = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8)).apply(light)
    mixed = cv2.addWeighted(light, .55, contrast, .45, 0)
    lab[:, :, 0] = cv2.addWeighted(mixed, 1.32, cv2.GaussianBlur(mixed, (0, 0), 1.1), -.32, 0)
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


def preview(file, cut=True, enhance=True, x=None, y=None):
    import cv2

    if not file:
        raise ValueError("Seleziona una foto.")
    focus = _focus(x, y)
    image = labels._resize(labels._decode(file.read(labels.MAX_BYTES + 1)), 1600)
    try:
        mask = _mask(image, focus) if cut else None
        if enhance:
            image = _enhance(image)
        if mask is not None:
            image = _cutout(image, mask)
        ok, jpg = cv2.imencode(".jpg", labels._resize(image, 1600), [cv2.IMWRITE_JPEG_QUALITY, 92])
    except cv2.error as exc:
        raise ValueError("Elaborazione non riuscita. Prova con un’altra foto.") from exc
    if not ok or jpg.size > labels.MAX_BYTES:
        raise ValueError("Anteprima troppo grande.")
    return jpg.tobytes(), mask is not None
