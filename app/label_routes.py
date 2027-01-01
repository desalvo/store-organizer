"""Authenticated, read-only print jobs. Resolve every ID from local inventory."""
from base64 import b64encode
from io import BytesIO
import re

from flask import Blueprint, abort, jsonify, render_template, request, send_file
from flask_login import login_required

from . import db, locations
from .database import fetchall
from .label_print import Label, PROFILES, Stock, export
from .i18n import tr

printing = Blueprint("printing", __name__)


@printing.after_request
def no_cache(response):
    response.headers["Cache-Control"] = "private, no-store"
    return response


def resolve(value):
    kind, _, key = value.partition(":")
    if kind == "article" and 0 < len(key) <= 256 and key.isalnum():
        article = db.get_article(key)
        if article:
            return Label(kind, key, article["name"], article["product_code"] or key, article["brand"],
                         article["image_url"])
    if kind == "location" and re.fullmatch("[a-f0-9]{32}", key):
        place = locations.get(key)
        if place:
            return Label(kind, key, place["name"], _place_path(place) or "Ubicazione")
    if kind == "batch" and re.fullmatch("[1-9][0-9]{0,17}", key):
        batch = db.get_article_batch(int(key))
        if batch:
            ref = f"#{key}"
            if batch["batch_code"]:
                ref += " · " + batch["batch_code"]
            return Label(kind, key, batch["article_name"], ref, batch["location"])
    raise ValueError(tr("Scheda assente o eliminata. Aggiorna la selezione."))


def _place_path(place):
    return " / ".join(place[k] for k in ("building","floor_name","room","position") if place[k])


@printing.get("/print-labels")
@login_required
def studio():
    selected = None
    if item := request.args.get("item"):
        try:
            label = resolve(item)
        except ValueError:
            abort(404)
        selected = dict(item=item, title=label.title, reference=label.reference, image_url=label.image_url)
    return render_template("print_labels.html", profiles=PROFILES, selected=selected)


@printing.get("/api/print-labels/search")
@login_required
def search():
    kind = request.args.get("kind")
    term = request.args.get("q", "").strip()[:150]
    params = {"q": "%" + term.lower() + "%", "exact": term.lower()}
    if kind == "article":
        rows = fetchall("""SELECT barcode AS key, name AS title, barcode AS ref, image_url FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) articles
            WHERE lower(barcode) LIKE :q OR lower(name) LIKE :q OR lower(brand) LIKE :q
            OR lower(inventree_search) LIKE :q OR lower(item_barcode) LIKE :q OR lower(pn_barcode) LIKE :q
            OR lower(shared_data) LIKE :q OR EXISTS (SELECT 1 FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) b WHERE
                b.article_barcode=articles.barcode AND lower(b.serial_numbers) LIKE :q)
            ORDER BY CASE WHEN lower(barcode)=:exact THEN 0 ELSE 1 END, lower(name),barcode LIMIT 25""", params)
    elif kind == "location":
        rows = fetchall("""SELECT uid AS key, name AS title, building,floor_name,room,position FROM (SELECT * FROM locations WHERE warehouse_id=:active_wh) locations
            WHERE lower(label) LIKE :q ORDER BY lower(label),uid LIMIT 25""", params)
        for place in rows:
            place["ref"] = _place_path(place)
    elif kind == "batch":
        rows = fetchall("""SELECT b.id AS key, a.name AS title, b.batch_code AS ref
            FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) b JOIN (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) a ON a.barcode=b.article_barcode
            WHERE lower(a.name) LIKE :q OR lower(b.article_barcode) LIKE :q OR lower(b.batch_code) LIKE :q
            OR CAST(b.id AS TEXT)=:exact ORDER BY b.id DESC LIMIT 25""", params)
    else:
        abort(400)
    return jsonify([dict(item=f"{kind}:{row['key']}", title=row["title"],
                         image_url=row["image_url"] if kind == "article" else "",
                         reference=(f"#{row['key']} " if kind == "batch" else "") + (row["ref"] or ""))
                    for row in rows])


@printing.post("/api/print-labels")
@login_required
def generate():
    items = request.form.getlist("item")
    fmt = request.form.get("format", "png")
    copies = request.form.get("copies", "1")
    if not 1 <= len(items) <= 50 or not re.fullmatch("[1-9][0-9]?", copies):
        return jsonify(error=tr("Seleziona fino a 50 schede e indica un numero intero di copie.")), 400
    if fmt == "preview" and (len(items) != 1 or copies != "1"):
        return jsonify(error=tr("Seleziona una sola etichetta per l’anteprima.")), 400
    try:
        stock = Stock.parse(request.form)
        labels = [resolve(item) for item in items]
        data, mime, ext = export(labels, stock, int(copies), "png" if fmt == "preview" else fmt)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    name = f"etichette-{stock.printer}-{stock.width:g}x{stock.height:g}mm.{ext}"
    if fmt == "preview":
        return jsonify(image="data:image/png;base64," + b64encode(data).decode("ascii"),
                       size=stock.png_size, png_dpi=stock.png_dpi,
                       payload=labels[0].payload(stock.symbol), filename=name)
    return send_file(BytesIO(data), mimetype=mime, as_attachment=True, download_name=name)
