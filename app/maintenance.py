"""One maintenance runner per container. DB claims also coordinate replicas."""
from datetime import datetime, timedelta, timezone
import json
import logging
import os
from pathlib import Path
import shutil
import uuid
import zipfile

from . import db
from .backup import backup_dir, build_full_backup
from .database import database_backend, execute, fetchone, fetchall, transaction
from .paths import project_path
from .i18n import tr

KINDS = ("DDT", "Bolla di consegna", "Scontrino", "Fattura", "Ordine", "Altro")
DEFAULT = {"frequency": "off", "time": "02:00", "weekday": 0, "destination": "volume"}


def now():
    return datetime.now(timezone.utc)


def valid_expiry(value):
    try:
        return datetime.strptime(value,"%Y-%m-%d").date().isoformat() == value and value > now().date().isoformat()
    except ValueError:
        return False


def lock():
    if database_backend() == "postgresql":
        execute("SELECT pg_advisory_xact_lock(1483310962)")


def schedule():
    return {**DEFAULT, **json.loads(db.get_config("backup.schedule", "{}"))}


def latest_slot(cfg, stamp):
    if cfg["frequency"] == "off":
        return None
    h, m = map(int, cfg["time"].split(":"))
    due = stamp.replace(hour=h, minute=m, second=0, microsecond=0)
    if due > stamp:
        due -= timedelta(days=1)
    if cfg["frequency"] == "weekly":
        due -= timedelta(days=(due.weekday() - cfg["weekday"]) % 7)
    return due


def remove_document(doc_id, actor, expired_on=None):
    """Serialize expiry against retention edits. Keep a retryable record on I/O errors."""
    with transaction():
        lock()
        doc = db.get_batch_document(doc_id)
        if not doc or (expired_on and not (doc["retain_until"] and doc["retain_until"] <= expired_on)):
            return False
        root = project_path(os.getenv("SO_UPLOAD_DIR", "uploads")).resolve()
        folder = root / "batches" / str(int(doc["batch_id"]))
        name = doc["stored_filename"]
        if not name or Path(name).name != name or folder.resolve() != folder:
            raise ValueError(tr("Percorso documento non valido."))
        execute("DELETE FROM batch_documents WHERE warehouse_id=:active_wh AND id=:id", {"id":doc_id})
        db.add_audit_log(actor, "document_expire" if expired_on else "document_delete", str(doc_id))
        (folder / name).unlink(missing_ok=True)
        return True


def purge(cutoff, actor, automatic=False):
    with transaction():
        lock()
        count = execute("DELETE FROM audit_log WHERE created_at < :day", {"day":cutoff}).rowcount
        if count or not automatic:
            db.add_audit_log(actor, "audit_auto_purge" if automatic else "audit_purge",
                             cutoff, f"eventi={count}")
        return count


def store_backup(destination, stamp):
    name = stamp.strftime("store-%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:12] + ".so-backup.zip"
    with build_full_backup(strict=True) as buf:
        with zipfile.ZipFile(buf) as zf:
            if zf.testzip() is not None:
                raise ValueError(tr("ZIP non valido."))
        size = buf.seek(0, 2)
        buf.seek(0)
        if destination == "s3":
            import boto3
            endpoint = os.getenv("SO_BACKUP_S3_ENDPOINT") or None
            if endpoint and not endpoint.startswith("https://"):
                raise ValueError(tr("S3 richiede HTTPS."))
            bucket = os.environ["SO_BACKUP_S3_BUCKET"]
            prefix = os.getenv("SO_BACKUP_S3_PREFIX", "store-organizer").strip("/")
            key = f"{prefix}/{name}" if prefix else name
            client = boto3.client("s3", endpoint_url=endpoint)
            client.upload_fileobj(buf, bucket, key, ExtraArgs={"ContentType":"application/zip"})
            if client.head_object(Bucket=bucket, Key=key)["ContentLength"] != size:
                raise ValueError(tr("Oggetto incompleto."))
        elif destination == "volume":
            folder = backup_dir()
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            out = folder / name
            tmp = out.with_suffix(".partial")
            try:
                with tmp.open("xb") as dest:
                    tmp.chmod(0o600)
                    shutil.copyfileobj(buf, dest, length=1024*1024)
                    dest.flush()
                    os.fsync(dest.fileno())
                if tmp.stat().st_size != size:
                    raise ValueError(tr("Copia incompleta."))
                tmp.replace(out)
            finally:
                tmp.unlink(missing_ok=True)
        else:
            raise ValueError(tr("Destinazione sconosciuta."))
    return name, size


def tick(stamp=None):
    stamp = stamp or now()
    day = stamp.date().isoformat()
    days = int(db.get_config("audit.days", "0"))
    if days:
        purge((stamp.date() - timedelta(days=days)).isoformat(), "system", True)
    from .database import maintenance_scope
    for row in fetchall("SELECT id,warehouse_id FROM batch_documents WHERE retain_until<>'' AND retain_until<=:day", {"day":day}):
        try:
            with maintenance_scope(row["warehouse_id"]):
                remove_document(row["id"], "system", day)
        except (ValueError, OSError):
            logging.error(tr("Errore di scadenza documento %s"), row["id"])
    with transaction():
        lock()
        cfg = schedule()
        slot = latest_slot(cfg, stamp)
        pending = db.get_config("backup.queue")
        if pending:
            destination = pending
            db.set_config("backup.queue", "")
        elif slot and slot.isoformat() > db.get_config("backup.last_slot"):
            destination = cfg["destination"]
            db.set_config("backup.last_slot", slot.isoformat())
        else:
            return
        db.set_config("backup.status", f"{stamp:%Y-%m-%d %H:%M} UTC · {destination} · in corso")
        db.add_audit_log("system", "backup_start", destination)
    try:
        name, size = store_backup(destination, stamp)
        result = f"Completato · {name} · {size:,} byte"
        action = "backup_success"
    except Exception as exc:
        result = f"Errore {type(exc).__name__}. Controlla spazio, allegati, destinazione e permessi."
        action = "backup_failure"
    with transaction():
        db.set_config("backup.status", f"{stamp:%Y-%m-%d %H:%M} UTC · {destination} · {result}")
        db.add_audit_log("system", action, destination, result)


def loop(event):
    while not event.wait(15):
        try:
            tick()
            from .plugins.workshop.services import scheduled
            scheduled(now())
        except Exception as exc:
            logging.error(tr("Manutenzione interrotta (%s)"), type(exc).__name__)
        from .plugins.workshop.services import switch_off
        for _ in range(3):
            try:
                switch_off()
            except Exception:
                logging.exception("Pending lights")
            if event.wait(15):
                return


if __name__ == "__main__":
    db.init_db()
    tick()
