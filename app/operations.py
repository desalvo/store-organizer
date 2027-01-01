"""Administrative retention, backup queue and inventory reporting endpoints."""
import csv
from datetime import date, datetime, timedelta, timezone
import io
import json
import os
import re

from flask import (Blueprint, Response, abort, flash, g, redirect, render_template, request, url_for)
from flask_login import current_user, login_required

from . import db, maintenance as jobs
from .database import execute, fetchall, fetchone, transaction
from .routes import _audit, require_admin, require_writer
from .i18n import tr

ops = Blueprint("ops", __name__)


@ops.app_context_processor
def common():
    def page_url(**args):
        return url_for(request.endpoint, **{**request.args.to_dict(), **args})
    return dict(document_kinds=jobs.KINDS, page_url=page_url)


@ops.after_app_request
def log_outcome(response):
    if (request.method in {"POST","PUT","PATCH","DELETE"} and request.endpoint
            and not getattr(g, "audited", False)):
        _audit("request", request.endpoint, f"{request.method} HTTP {response.status_code}")
    if request.blueprint == "ops":
        response.headers["Cache-Control"] = "private, no-store"
    return response


def csv_response(filename, rows):
    output = io.StringIO(newline="")
    writer = csv.writer(output, delimiter=";")

    def safe(value):
        if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + value
        return value

    for row in rows:
        writer.writerow([safe(value) for value in row])
    return Response("\ufeff"+output.getvalue(), content_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition":f'attachment; filename="{filename}.csv"'})


def day(raw):
    try:
        if raw and date.fromisoformat(raw).isoformat() == raw:
            return date.fromisoformat(raw)
    except ValueError:
        pass
    abort(400, tr("Data non valida."))


def window():
    start, end = [day(request.args[key]) if request.args.get(key) else None for key in ("start","end")]
    if (start and end and end < start) or end == date.max:
        abort(400, tr("Intervallo non valido."))
    return start, end


def page():
    return max(1,min(10000000,request.args.get("page",1,type=int)))


def audit_view():
    start, end = window()
    params = dict(actor=request.args.get("actor","").strip(), action=request.args.get("action","").strip(),
                  query="%"+request.args.get("q","").strip().lower()+"%",
                  first=str(start or date.min), until=str(end+timedelta(days=1) if end else date.max),
                  limit=51, offset=50*(page()-1))
    sql = """SELECT id,created_at,actor,action,target,details FROM audit_log
             WHERE created_at>=:first AND created_at<:until
             AND (:actor='' OR lower(actor)=lower(:actor)) AND (:action='' OR action=:action)
             AND lower(actor||' '||action||' '||target||' '||details) LIKE :query ORDER BY id DESC"""
    if request.args.get("export") == "csv":
        rows = fetchall(sql, params)
        _audit("audit_export", details=f"eventi={len(rows)}")
        return csv_response("audit", [["ID","Data UTC","Operatore","Operazione","Oggetto","Dettaglio"],
                                      *(list(r.values()) for r in rows)])
    rows = fetchall(sql+" LIMIT :limit OFFSET :offset", params)
    actions = fetchall("SELECT DISTINCT action FROM audit_log ORDER BY action")
    _audit("audit_view")
    return render_template("admin_audit.html", logs=rows[:50], more=len(rows)>50, page=page(),
                           actions=actions, retention=db.get_config("audit.days","0"), today=jobs.now().date())


@ops.post("/admin/audit/retention")
@login_required
@require_admin
def audit_retention():
    if request.form.get("confirm") != "1":
        abort(400)
    if request.form.get("op") == "schedule":
        days = request.form.get("days",type=int)
        if days is None or not 0 <= days <= 36500:
            abort(400)
        with transaction():
            jobs.lock()
            db.set_config("audit.days", str(days))
            _audit("audit_retention", details=f"giorni={days}")
        flash(tr("Conservazione audit aggiornata."), "ok")
    elif request.form.get("op") == "purge":
        cutoff = day(request.form.get("before"))
        if cutoff > jobs.now().date():
            abort(400)
        count = jobs.purge(str(cutoff), current_user.username)
        g.audited = True
        flash(tr('Eliminati {} eventi precedenti al {} UTC.', count, cutoff),"ok")
    else:
        abort(400)
    return redirect(url_for("store_organizer.admin_audit"))


@ops.get("/documents")
@login_required
@require_writer
def documents():
    args = dict(query="%"+request.args.get("q","").lower().strip()+"%",kind=request.args.get("kind",""),
                batch=request.args.get("batch",0,type=int), offset=50*(page()-1))
    rows = fetchall("""SELECT d.*, b.id AS active FROM (SELECT * FROM batch_documents WHERE warehouse_id=:active_wh) d
        LEFT JOIN (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) b ON d.batch_id=b.id
        WHERE (:kind='' OR kind=:kind) AND (:batch=0 OR batch_id=:batch)
          AND lower(COALESCE(d.article_barcode,'')||' '||COALESCE(article_name,'')||' '||
              COALESCE(batch_label,'')||' '||original_filename||' '||kind) LIKE :query
        ORDER BY d.id DESC LIMIT 51 OFFSET :offset""", args)
    _audit("documents_view")
    return render_template("documents.html", documents=rows[:50], more=len(rows)>50, page=page())


@ops.post("/documents/<int:doc_id>")
@login_required
@require_admin
def document_action(doc_id):
    op = request.form.get("op")
    if request.form.get("confirm") != "1":
        abort(400)
    if op == "delete":
        if not jobs.remove_document(doc_id, current_user.username):
            abort(404)
        g.audited = True
        flash(tr("Documento eliminato dall’archivio attivo."), "ok")
    elif op == "retention":
        until = request.form.get("retain_until","")
        if until and not jobs.valid_expiry(until):
            abort(400, tr("Scegli una data futura oppure lascia il campo vuoto."))
        with transaction():
            jobs.lock()
            if not execute("UPDATE batch_documents SET retain_until=:until WHERE warehouse_id=:active_wh AND id=:id",
                           {"id":doc_id,"until":until}).rowcount:
                abort(404)
            _audit("document_retention",str(doc_id),until or "senza scadenza")
        flash(tr("Scadenza aggiornata."), "ok")
    else:
        abort(400)
    return redirect(url_for("ops.documents"))


def _backup_status(status):
    parts = status.split(" · ")
    if len(parts) < 3:
        return tr(status)
    if parts[2].startswith("Errore "):
        kind = parts[2][7:].split(".", 1)[0]
        parts[2] = tr("Errore {}. Controlla spazio, allegati, destinazione e permessi.", kind)
    else:
        parts[2] = tr(parts[2])
    if len(parts) == 5 and parts[4].endswith(" byte"):
        parts[4] = parts[4][:-4] + tr("byte")
    return " · ".join(parts)


@ops.route("/admin/backups", methods=["GET","POST"])
@login_required
@require_admin
def backups():
    from . import model_recovery, vision
    recovery = vision.read(model_recovery.QUEUE) or {}
    if request.method == "POST" and request.form.get("op") == "recover_models":
        if recovery.get("status") != "failed" or request.form.get("confirm") != "1":
            abort(400)
        model_recovery.request_retry()
        _audit("model_recovery_retry")
        return redirect(url_for("ops.backups"))
    s3 = bool(os.getenv("SO_BACKUP_S3_BUCKET"))
    if request.method == "POST":
        dest = request.form.get("destination")
        op = request.form.get("op")
        if dest not in ("volume","s3") or (dest=="s3" and not s3):
            abort(400)
        with transaction():
            jobs.lock()
            if op == "run":
                if db.get_config("backup.queue"):
                    abort(409, tr("È già presente una richiesta in coda."))
                db.set_config("backup.queue",dest)
                _audit("backup_queue",dest)
                flash(tr("Backup richiesto. Ricarica la pagina per verificarne l’esito."),"ok")
            elif op == "schedule":
                freq = request.form.get("frequency")
                clock = request.form.get("time","")
                weekday = request.form.get("weekday",0,type=int)
                if (freq not in ("off","daily","weekly") or weekday not in range(7)
                        or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",clock)):
                    abort(400)
                cfg = dict(destination=dest,frequency=freq,time=clock,weekday=weekday)
                db.set_config("backup.schedule",json.dumps(cfg))
                db.set_config("backup.last_slot", jobs.now().isoformat())
                _audit("backup_schedule",dest,freq)
                flash(tr("Pianificazione salvata."),"ok")
            else:
                abort(400)
        return redirect(url_for("ops.backups"))
    cfg = jobs.schedule()
    slot = jobs.latest_slot(cfg, jobs.now())
    upcoming = slot + timedelta(days=1 if cfg["frequency"]=="daily" else 7) if slot else None
    return render_template("backups.html",recovery=recovery,cfg=cfg,s3=s3,upcoming=upcoming,queue=db.get_config("backup.queue"),
                           status=_backup_status(db.get_config("backup.status","Nessuna esecuzione registrata.")))


@ops.get("/statistics")
@login_required
def statistics():
    from .reports import report
    with transaction(snapshot=True):
        result = report(request.args, *window())
    if request.args.get("export"):
        kind = request.args["export"]
        if kind not in result["exports"]:
            abort(400)
        _audit("report_export", kind)
        return csv_response(kind, result["exports"][kind])
    return render_template("statistics.html", **result)


@ops.get("/inventory")
@login_required
def warehouse():
    from .reports import snapshot
    with transaction(snapshot=True):
        observed = datetime.now(timezone.utc).strftime("%d/%m/%Y · %H:%M:%S UTC")
        result = snapshot(request.args)
    rows = result.pop("rows")
    if request.args.get("export") == "csv":
        _audit("report_export", "inventory")
        def export():
            yield ["Rilevazione", "Codice", "Articolo", "Produttore", "ID lotto", "Lotto",
                   "Ubicazione", "Unità", "Acquisto unitario", "Valuta"]
            for row in rows:
                for lot in row["lots"]:
                    yield [observed, row["code"], row["name"], row["maker"], lot["id"], lot["batch_code"],
                           lot["location"], lot["quantity"], lot["purchase_unit_price"],
                           lot["purchase_currency"] or row["currency"]]
        return csv_response("inventario", export())
    pages = max(1, (len(rows)+39)//40)
    page = max(1, min(pages, request.args.get("page", 1, type=int)))
    return render_template("warehouse.html", observed=observed, count=len(rows), page=page, pages=pages,
                           entries=rows[40*(page-1):40*page], **result)
