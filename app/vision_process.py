"""One supervisor in the entrypoint. Gunicorn workers never spawn model processes."""
import hashlib
import os
from pathlib import Path
import secrets
import signal
import shutil
import subprocess  # nosec B404
import sys
import threading
import time

import requests

from . import vision as v


class Cancelled(Exception):
    pass


class Fault(Exception):
    """Fixed user-facing errors only."""


def publish(cfg, phase, detail="", progress=0, **extra):
    v.write("status.json", dict(phase=phase, revision=cfg["revision"], time=time.time(),
                                progress=progress, detail=detail, **extra))


def matches(path, item):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != item[2]:
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == item[3]


def download(cfg, item, cancelled, offset, total):
    name, filename, size, expected = item
    final = v.models() / filename
    part = final.with_suffix(".part")
    last = -10
    try:
        # Only URLs and digests explicitly pinned in this release are accepted.
        with requests.get(v.BASE + name, stream=True, timeout=(15, 60)) as response:
            response.raise_for_status()
            if not response.url.startswith("https://"):
                raise Fault("Origine del modello non valida.")
            checksum = hashlib.sha256()
            written = 0
            with part.open("xb") as output:
                for chunk in response.iter_content(1024 * 1024):
                    if cancelled():
                        raise Cancelled
                    written += len(chunk)
                    if written > size:
                        raise Fault("Dimensione del modello inattesa.")
                    output.write(chunk)
                    checksum.update(chunk)
                    if time.monotonic() - last > 1:
                        last = time.monotonic()
                        publish(cfg, "download", "Download da Hugging Face", (offset + written) * 100 // total)
                output.flush()
                os.fsync(output.fileno())
        if written != size or checksum.hexdigest() != expected:
            raise Fault("Impronta del modello errata. Download scartato.")
        os.replace(part, final)
    finally:
        part.unlink(missing_ok=True)


def provision(cfg, cancelled):
    folder = v.models()
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    publish(cfg, "verify", "Verifica delle impronte SHA-256")
    missing = []
    for key in (cfg["variant"], "projector"):
        item = v.FILES[key]
        target = folder / item[1]
        target.with_suffix(".part").unlink(missing_ok=True)
        if not matches(target, item):
            missing.append(item)
    total = sum(item[2] for item in missing)
    if total and shutil.disk_usage(folder).free < total + v.RESERVE:
        raise Fault(f"Spazio insufficiente. Servono {(total + v.RESERVE) / 1024**3:.2f} GiB liberi.")
    done = 0
    for item in missing:
        for attempt in range(3):
            if cancelled():
                raise Cancelled
            try:
                download(cfg, item, cancelled, done, total)
                break
            except requests.RequestException:
                if attempt == 2:
                    raise Fault("Download interrotto. Verifica spazio, DNS e accesso a Hugging Face.") from None
                time.sleep(2)
        done += item[2]


def remove_files(cfg):
    if v.read("removed.json") == cfg["revision"]:
        return
    for _, filename, _, _ in v.FILES.values():
        path = v.models() / filename
        path.unlink(missing_ok=True)
        path.with_suffix(".part").unlink(missing_ok=True)
    v.write("removed.json", cfg["revision"])


def launch(cfg, token):
    runtime = Path(os.getenv("SO_LLAMA_ROOT", "/opt/store-llama"))
    libs = runtime / "usr/lib/x86_64-linux-gnu"
    app = runtime / "app"
    folder = v.models()
    # Do not inherit application credentials, provider keys or the proxy environment.
    env = {"HOME": str(v.home().absolute()), "LLAMA_API_KEY": token, "OMP_NUM_THREADS": str(cfg["threads"])}
    args = [sys.executable, "-I", str(Path(__file__).with_name("vision_exec.py")), str(cfg["ram"]),
            str(libs / "ld-linux-x86-64.so.2"), "--library-path", f"{app}:{libs}", str(app / "llama-server"),
            "--host", "127.0.0.1", "--port", "18089", "--alias", "Qwen3VL-2B",
            "--model", str(folder / v.FILES[cfg["variant"]][1]), "--mmproj", str(folder / v.FILES["projector"][1]),
            "--image-max-tokens", "256", "--ctx-size", "4096", "--parallel", "1",
            "--threads", str(cfg["threads"]), "--threads-batch", str(cfg["threads"]),
            "--sleep-idle-seconds", str(cfg["idle"]), "--n-gpu-layers", "0", "--no-webui", "--offline"]
    return subprocess.Popen(args, cwd=app, env=env, stdin=subprocess.DEVNULL,  # nosec B603
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def stop(child):
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=8)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


def serve(cfg, cancelled):
    provision(cfg, cancelled)
    if cancelled():
        return
    token = secrets.token_hex(32)
    publish(cfg, "loading", "Avvio del motore CPU", 100)
    child = launch(cfg, token)
    try:
        deadline = time.monotonic() + 180
        with requests.Session() as session:
            session.trust_env = False
            while not cancelled():
                if child.poll() is not None:
                    raise Fault("Motore terminato. Controlla memoria e limiti del container.")
                if time.monotonic() >= deadline:
                    raise Fault("Avvio troppo lento. Controlla le risorse del container.")
                try:
                    r = session.get("http://127.0.0.1:18089/v1/models", timeout=2, allow_redirects=False,
                                    headers={"Authorization": "Bearer " + token})
                    if r.status_code == 200 and r.json().get("data"):
                        break
                except requests.RequestException:
                    pass
                publish(cfg, "loading", "Avvio del motore CPU", 100)
                time.sleep(1)
        if cancelled():
            return
        # The previous quantization remains usable until the new one has started.
        old = "q8" if cfg["variant"] == "q4" else "q4"
        (v.models() / v.FILES[old][1]).unlink(missing_ok=True)
        last = -10
        while not cancelled():
            if child.poll() is not None:
                raise Fault("Motore arrestato in modo inatteso. Premi Avvia per riprovare.")
            if time.monotonic() - last >= 10:
                publish(cfg, "ready", "Motore disponibile su CPU", 100, token=token)
                last = time.monotonic()
            time.sleep(0.5)
    finally:
        stop(child)


def supervise(event):
    from . import model_recovery
    last = None
    last_report = -10
    while not event.is_set():
        cfg = v.config()
        try:
            recovery = model_recovery.recover(event)
        except (ValueError, OSError, TypeError, KeyError):
            event.wait(5)
            continue
        if event.is_set() or cfg["revision"] != v.config()["revision"]:
            continue
        signature = (cfg["revision"], cfg["provider"], recovery.get("ticket"))
        if signature != last:
            phase, detail = "idle", "Motore locale fermo"
            last = signature

            def cancelled():
                return (event.is_set() or v.config()["revision"] != cfg["revision"]
                        or (v.read(model_recovery.QUEUE) or {}).get("status")=="pending")

            try:
                if cfg.get("remove"):
                    remove_files(cfg)
                    detail = "Modelli locali rimossi"
                elif model_recovery.blocked(cfg, recovery):
                    raise Fault("Verifica i modelli in Admin → Backup.")
                elif cfg["provider"] == "embedded":
                    serve(cfg, cancelled)
                    continue
            except Cancelled:
                continue
            except Fault as exc:
                phase, detail = "error", str(exc)
            except (OSError, ValueError, KeyError, TypeError):
                phase, detail = "error", "Controlla il volume, i permessi e la versione del motore."
            last_report = -10
        if time.monotonic() - last_report >= 10:
            try:
                publish(cfg, phase, detail)
            except OSError:
                pass
            last_report = time.monotonic()
        event.wait(0.5)


def run(command):
    """PID 1 forwards termination to Gunicorn and reaps its private vision worker."""
    event = threading.Event()
    (v.home() / "status.json").unlink(missing_ok=True)
    web = subprocess.Popen(command)  # nosec B603

    def forward(signum, _frame):
        event.set()
        if web.poll() is None:
            web.send_signal(signum)

    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, forward)
    worker = threading.Thread(target=supervise, args=(event,), daemon=True)
    from .maintenance import loop
    scheduler = threading.Thread(target=loop, args=(event,), daemon=True)
    scheduler.start()
    worker.start()
    try:
        return web.wait()
    finally:
        event.set()
        worker.join(timeout=10)
        scheduler.join(timeout=10)
        (v.home() / "status.json").unlink(missing_ok=True)
