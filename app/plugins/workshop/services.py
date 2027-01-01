"""Only operator-provisioned destinations. No URLs or tokens from the browser."""

import json
import logging
import os
import re
import time
from urllib.parse import urlsplit

import requests

from ... import locations, maintenance
from ...database import transaction
from ...i18n import tr
from .store import clean, fail, put, read, records, remove, stale


def remote(service, suffix="", **kwargs):
    url = os.getenv("SO_" + service + "_URL", "").strip()
    token = os.getenv("SO_" + service + "_TOKEN", "")
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username is not None:
        raise ValueError(tr("Servizio non configurato."))
    headers = {"Authorization": "Bearer " + token} if token else {}
    try:
        with requests.post(
            url.rstrip("/") + suffix,
            headers=headers,
            stream=True,
            timeout=(4, 60 if service == "VOICE" else 10),
            allow_redirects=False,
            **kwargs,
        ) as result:
            if not 200 <= result.status_code < 300:
                fail()
            if service in ("HA", "ALERT"):
                return {}
            buf = bytearray()
            for chunk in result.iter_content(16384):
                buf.extend(chunk)
                if len(buf) > 4000000:
                    fail()
            obj = json.loads(buf)
            if not isinstance(obj, dict):
                fail()
            return obj
    except (requests.RequestException, ValueError, RecursionError) as exc:
        raise ValueError(tr("Servizio non disponibile. Riprova.")) from exc


def transcribe(upload, language):
    if upload is None:
        fail()
    raw = upload.read(4000001)
    ext = {"audio/mp4": "mp4", "audio/webm": "webm", "audio/ogg": "ogg", "audio/wav": "wav"}.get(
        upload.mimetype
    )
    if not ext or not 16 <= len(raw) <= 4000000:
        fail()
    from . import voice

    if not os.getenv("SO_VOICE_URL"):
        return clean(voice.decode(raw, ext, language, read("settings", "model", "base")), 320)
    data = remote(
        "VOICE",
        files={"file": ("voice." + ext, raw, upload.mimetype)},
        data=dict(language=language, model=os.getenv("SO_VOICE_MODEL") or "whisper-1"),
    )
    if not isinstance(data.get("text"), str):
        fail()
    return clean(data["text"], 320)


def light(target, on):
    state = "on" if on else "off"
    if re.fullmatch(r"light\.[a-z0-9_]+", target):
        remote("HA", "/api/services/light/turn_" + state, json={"entity_id": target})
    elif re.fullmatch(r"mqtt:[a-zA-Z0-9_./-]{1,160}", target):
        remote(
            "HA",
            "/api/services/mqtt/publish",
            json={"topic": target[5:], "payload": state.upper(), "retain": False},
        )
    else:
        fail()


def illuminate(uid):
    # Persist the off job before sending ON. Failed or interrupted requests leave a retry.
    with transaction():
        maintenance.lock()
        target = read("lamp", uid)
        if not target or not locations.get(uid) or read("module", "lights") != "enabled":
            stale()
        put("timer", target, time.time() + 30)
    light(target, True)


def switch_off():
    if not records("timer"):
        return
    with transaction():
        maintenance.lock()
        for target, until in records("timer").items():
            if time.time() >= until:
                try:
                    light(target, False)
                except ValueError:
                    logging.warning("Workshop light off pending")
                else:
                    remove("timer", target)


def scheduled(stamp):
    from .supply import alerts, refresh

    states = records("module")
    enabled = {k for k, s in states.items() if s == "enabled"}
    if "prices" in enabled and os.getenv("SO_PRICE_URL"):
        with transaction():
            maintenance.lock()
            last = read("settings", "price_day")
            if last != stamp.date().isoformat():
                put("settings", "price_day", stamp.date().isoformat())
        if last != stamp.date().isoformat():
            try:
                refresh()
            except ValueError:
                logging.warning("Price feed unavailable")
                remove("settings", "price_day")
    if os.getenv("SO_ALERT_URL") and enabled.intersection({"orders", "warranty", "loans"}):
        with transaction():
            maintenance.lock()
            rows = alerts(enabled)
            summary = [(r["kind"], r["code"], r["amount"], r["due"]) for r in rows]
            previous = read("settings", "sent")
            if summary and [list(t) for t in summary] != previous:
                remote("ALERT", json=dict(alerts=summary))
            put("settings", "sent", summary)
