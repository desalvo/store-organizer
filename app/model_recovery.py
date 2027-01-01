"""Restore installed, redistributable model identities from a trusted offline backup.

Only the catalog compiled into this image can provide a URL, filename and digest.
The application stays available if the network or an old model is unavailable.
"""

import hashlib
import secrets
import shutil

from . import vision
from .plugins.workshop import voice

QUEUE = "recovery.json"


def catalog():
    entries = {}
    for key, (remote, filename, size, digest) in vision.FILES.items():
        entries["vision." + key] = (
            vision.models() / filename,
            dict(id=remote, bytes=size, sha256=digest, origin=vision.BASE + remote),
        )
    for key, (size, digest) in voice.MODELS.items():
        path = voice.path(key)
        entries["voice." + key] = (
            path,
            dict(id=path.name, bytes=size, sha256=digest, origin=voice.BASE + path.name),
        )
    return entries


def inventory(excluded):
    entries = {}
    for name, (path, spec) in catalog().items():
        excluded.add(path.resolve())
        if path.is_file() and not path.is_symlink():
            entries[name] = spec
    variant = vision.config()
    if variant["provider"] == "embedded" and not variant.get("remove"):
        for key in ("vision." + variant["variant"], "vision.projector"):
            if key in catalog():
                entries.setdefault(key, catalog()[key][1])
    # A second backup during offline recovery must retain unavailable originals.
    entries.update((vision.read(QUEUE) or {}).get("models", {}))
    return entries


def selected(family):
    """An explicit selection supersedes pending recovery for this model family."""
    recovery = vision.read(QUEUE) or {}
    if recovery.get("status") == "failed":
        keep = {k: v for k, v in recovery["models"].items() if not k.startswith(family + ".")}
        vision.write(QUEUE, dict(recovery, models=keep, status="failed" if keep else "complete"))


def request_retry():
    recovery = vision.read(QUEUE) or {}
    if recovery.get("status") != "failed":
        raise ValueError()
    vision.write(QUEUE, dict(recovery, status="pending", ticket=secrets.token_hex(8)))


def recover(event):
    from . import vision_process as worker
    import requests

    queue = vision.read(QUEUE) or {}
    if queue.get("status") != "pending":
        return queue
    cfg = vision.config()
    allowed = catalog()
    pending = dict(queue["models"])

    def cancelled():
        return event.is_set() or cfg["revision"] != vision.config()["revision"]

    for name, spec in queue["models"].items():
        if cancelled():
            return queue
        if name not in allowed or spec != allowed[name][1]:
            continue
        path, _ = allowed[name]
        key = name.split(".", 1)[1]
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            correct = False
            if path.is_file() and not path.is_symlink() and path.stat().st_size == spec["bytes"]:
                with path.open("rb") as f:
                    correct = hashlib.file_digest(f, "sha256").hexdigest() == spec["sha256"]
            if not correct:
                if shutil.disk_usage(path.parent).free < spec["bytes"] + vision.RESERVE:
                    continue
                if name.startswith("voice."):
                    voice.install(key)
                else:
                    path.with_suffix(".part").unlink(missing_ok=True)
                    worker.download(cfg, vision.FILES[key], cancelled, 0, spec["bytes"])
            pending.pop(name)
        except (ValueError, OSError, worker.Fault, worker.Cancelled, requests.RequestException):
            continue
    if cancelled():
        return queue
    result = dict(
        queue, models=pending, status="failed" if pending else "complete", revision=cfg["revision"]
    )
    vision.write(QUEUE, result)
    return result


def blocked(cfg, recovery):
    """Never silently substitute a new revision of a previously selected model."""
    return (
        cfg["provider"] == "embedded"
        and recovery.get("revision") == cfg["revision"]
        and any(
            name in recovery.get("models", {})
            for name in ("vision.projector", "vision." + cfg["variant"])
        )
    )
