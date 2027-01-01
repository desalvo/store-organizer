"""Stock observations and current inventory. Never infer earlier stock from today's lots."""
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
import re
import json

from . import db
from .database import fetchall
from .i18n import tr


def price(value):
    text = str(value or "").strip().replace(",",".")
    if re.fullmatch(r"\d{1,15}(?:\.\d{1,10})?", text):
        return Decimal(text)
    return None


def number(value):
    return f"{value:.4f}".rstrip("0").rstrip(".") if value is not None else "—"


def series(events, currency, start, end):
    balances, prices = {}, {}
    points, moves = [], []
    total = added = removed = 0
    cost = Decimal(0)
    opening = None
    for event in events:
        stamp = str(event["created_at"])[:19]
        when = date.fromisoformat(stamp[:10])
        if end and when > end:
            continue
        code, qty = event["barcode"], event["quantity"]
        change = qty - balances.get(code,0)
        total += change
        balances[code] = qty
        cost -= prices.pop(code,Decimal(0))
        unit = price(event["price"])
        if unit is not None and event["currency"] == currency and event["reason"] != "eliminazione":
            cost += unit
            prices[code] = unit
        average = cost/len(prices) if prices else None
        point = (stamp, total, average)
        if start and when < start:
            opening = (start.isoformat(),total,average)
            continue
        if opening:
            points.append(opening)
            opening = None
        points.append(point)
        if event["reason"] == "apertura":
            change = None
        elif change > 0:
            added += change
        else:
            removed -= change
        moves.append((stamp,code,event["name"],event["reason"],change,qty,event["price"],event["currency"]))
    if opening:
        points.append(opening)
    return points,moves,added,removed


def plot(points, column):
    values = [p[column] for p in points if p[column] is not None]
    if not values:
        return None
    high, low = max(values), min(values)
    span = high-low or 1
    # Retain extrema in each column on long series. Preserve gaps in price coverage.
    step = max(1, (len(points)+299)//300)
    marks, lines, path = [], [], []
    for i in range(0,len(points),step):
        block = range(i,min(i+step,len(points)))
        valid = [j for j in block if points[j][column] is not None]
        selected = {block[0],block[-1]}
        if valid:
            selected.update((min(valid,key=lambda j:points[j][column]),max(valid,key=lambda j:points[j][column])))
        if len(valid) < len(block):
            selected.add(next(j for j in block if points[j][column] is None))
        for j in sorted(selected):
            p = points[j]
            if p[column] is None:
                if path:
                    lines.append(" ".join(path))
                    path = []
                continue
            x = round(10+580*j/max(1,len(points)-1),2) if len(points)>1 else 300
            y = round(158-140*float((p[column]-low)/span),2) if high!=low else 86
            path.append(f"{x},{y}")
            marks.append((x,y,p[0],number(p[column])))
    if path:
        lines.append(" ".join(path))
    return dict(lines=lines, marks=marks, high=number(high), low=number(low), first=points[0][0],
                last=points[-1][0], final=number(points[-1][column]), count=len(points))


def report(args,start,end):
    category = args.get("category",type=int)
    maker, code = args.get("brand",""),args.get("barcode","").strip()
    threshold = max(0,args.get("threshold",5,type=int))
    currency = args.get("currency","EUR").upper()
    categories = db.list_categories()
    names = {c["id"]:c["path"] for c in categories}
    include = set(db._category_descendant_ids(category)) if category else None
    groups, batches = defaultdict(list), defaultdict(list)
    for row in fetchall("SELECT * FROM (SELECT * FROM article_categories WHERE warehouse_id=:active_wh) article_categories"):
        groups[row["article_barcode"]].append(row["category_id"])
    for row in fetchall("SELECT * FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches ORDER BY batch_date,id"):
        batches[row["article_barcode"]].append(row)
    items, brands, codes, display = {}, set(), {}, {}
    owners = {r["barcode"] for r in db.stock_codes.matches(code)} if code else set()
    for a in fetchall("SELECT barcode,name,brand,currency,image_url,inventree_data FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) articles ORDER BY lower(name)"):
        key = a["barcode"]
        display[key] = json.loads(a["inventree_data"] or "{}").get("product_code") or key
        codes[display[key]] = a["name"]
        makers = db.brand_names(a)
        brands.update(makers)
        if (code and key not in owners) or (maker and maker not in makers) or (include and not include.intersection(groups[key])):
            continue
        items[key] = a
    events, currencies, latest = [], {"EUR"}, {}
    for event in fetchall("SELECT * FROM (SELECT * FROM inventory_history WHERE warehouse_id=:active_wh) inventory_history ORDER BY created_at,id"):
        key = event["barcode"]
        currencies.add(event["currency"] or "EUR")
        if key in items or (key not in display and not maker and not category and (not code or code == key)):
            events.append(event)
            latest[key] = event
    points,moves,added,removed = series(events,currency,start,end)
    moves = [(row[0], display.get(row[1], row[1]), *row[2:]) for row in moves]
    stock = zero = low = missing = no_photo = known_units = 0
    value = Decimal(0)
    by_brand, by_location, by_stock, by_category = Counter(), Counter(), Counter(), Counter()
    purchases = []
    catalogue = [["Codice","Articolo","Produttori","Categorie","Giacenza","Lotti","Prezzo riferimento","Valuta"]]
    lots = [["Codice","Articolo","ID lotto","Lotto","Data","Ubicazione","Quantità","Costo unitario","Valuta","Seriali"]]
    rows = []
    for key,a in items.items():
        obs = latest.get(key,{})
        qty = obs.get("quantity",0)
        stock += qty
        zero += qty == 0
        low += 0 < qty <= threshold
        unit = price(obs.get("price")) if obs.get("currency")==currency else None
        if unit is not None:
            value += qty*unit
            known_units += qty
        missing += unit is None
        no_photo += not a["image_url"]
        by_brand[a["brand"] or tr("Non indicato")] += qty
        by_stock[a["name"]+" · "+display[key]] += qty
        paths = sorted(names[g] for g in groups[key] if g in names)
        by_category[paths[0] if paths else tr("Senza categoria")] += qty
        catalogue.append([display[key],a["name"],", ".join(sorted(db.brand_names(a)))," | ".join(paths),
                          qty,len(batches[key]),obs.get("price"),obs.get("currency")])
        rows.append(dict(code=key,product_code=display[key],name=a["name"],qty=qty,price=number(unit),amount=number(unit*qty if unit is not None else None),
                         brand=a["brand"],lots=len(batches[key])))
        for batch in batches[key]:
            money = batch["purchase_currency"] or a["currency"] or "EUR"
            currencies.add(money)
            try:
                acquired = date.fromisoformat(batch["batch_date"] or "")
            except ValueError:
                acquired = None
            cost = price(batch["purchase_unit_price"])
            if (acquired and cost is not None and money==currency
                    and (not start or acquired>=start) and (not end or acquired<=end)):
                purchases.append((str(acquired),key,cost))
            by_location[batch["location"] or tr("Senza ubicazione")] += batch["quantity"]
            lots.append([display[key],a["name"],batch["id"],batch["batch_code"],batch["batch_date"],batch["location"],
                         batch["quantity"],batch["purchase_unit_price"],batch["purchase_currency"] or a["currency"] or "EUR",
                         batch["serial_numbers"]])
    rows.sort(key=lambda r:r["qty"])
    kpi = [("Articoli",len(items)),("Unità",stock),(tr("Valore stimato ·")+" "+currency,f"{value:,.2f}"),
           ("Unità valorizzate",f"{known_units} / {stock}"),("Esauriti",zero),(tr("Scorta da 1 a {}", threshold),low),
           ("Lotti",len(lots)-1),(tr("Senza prezzo ·")+" "+currency,missing),("Senza foto",no_photo)]
    charts = [("Giacenza · unità",plot(points,1)),(tr("Prezzo medio ·")+" "+currency,plot(points,2))]
    if purchases:
        charts.append((tr("Acquisti datati · prezzo per lotto ·")+" "+currency,plot(sorted(purchases),2)))
    rankings = [(name,stat.most_common(6)) for name,stat in
                (("Articoli",by_stock),("Ubicazioni",by_location),("Produttori principali",by_brand),
                 ("Categorie · prima in ordine alfabetico",by_category))]
    exports = dict(articoli=catalogue,giacenze=lots,
                   movimenti=[["Data UTC","Codice","Articolo","Evento","Variazione","Saldo","Prezzo","Valuta"],*moves])
    from .plugins.registry import reports
    exports.update(reports(exports,threshold))
    return dict(kpi=kpi, charts=charts, rankings=rankings, items=rows, moves=moves[-30:][::-1],
                added=added, removed=removed, exports=exports, brands=sorted(brands), codes=codes,
                categories=categories, currency=currency, currencies=sorted(currencies), threshold=threshold)


def snapshot(args):
    """Single read snapshot. Count each SKU and each lot once, even with multiple categories."""
    from . import locations
    all_places = locations.options()
    place = args.get("place", "")
    status = args.get("stock", "")
    term = args.get("q", "").strip().casefold()
    owners = {r["barcode"] for r in db.stock_codes.matches(term)} if term else set()
    threshold = max(0, args.get("threshold", 5, type=int))
    categories = args.get("category", type=int)
    category_options = db.list_categories()
    wanted = set(db._category_descendant_ids(categories)) if categories else None
    groups = defaultdict(set)
    if wanted is not None:
        for link in fetchall("SELECT article_barcode,category_id FROM (SELECT * FROM article_categories WHERE warehouse_id=:active_wh) article_categories"):
            groups[link["article_barcode"]].add(link["category_id"])
    grouped = defaultdict(list)
    for lot in fetchall("""SELECT id,article_barcode,batch_code,quantity,location,location_id,
            purchase_currency,purchase_unit_price FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches ORDER BY location,id"""):
        grouped[lot["article_barcode"]].append(lot)
    totals, by_place, values = Counter(), Counter(), Counter()
    rows = []
    for item in fetchall("""SELECT barcode,name,brand,quantity,currency,inventree_data,item_barcode,pn_barcode
                            FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) articles ORDER BY lower(name),barcode"""):
        key = item["barcode"]
        if wanted is not None and not wanted.intersection(groups[key]):
            continue
        data = json.loads(item.pop("inventree_data") or "{}")
        item["code"] = data.get("product_code") or key
        item["maker"] = ", ".join(sorted(db.brand_names(dict(item, inventree=data))))
        if term and key not in owners and term not in " ".join((key, item["name"], item["maker"], item["code"], item["item_barcode"] or "", item["pn_barcode"] or "")).casefold():
            continue
        lots = grouped.get(key, [])
        # Keep legacy unbatched stock visible, including articles exhausted before migration.
        if not lots:
            lots = [dict(id=None, location_id="", location="", quantity=item["quantity"] or 0,
                         purchase_unit_price="", purchase_currency="", batch_code="")]
        if place:
            lots = [b for b in lots if (b["location_id"] or "-") == place]
        if not lots:
            continue
        qty = sum(b["quantity"] for b in lots)
        state = "empty" if qty == 0 else "low" if qty <= threshold else "ok"
        if status and status != state:
            continue
        totals[state] += 1
        totals["units"] += qty
        for b in lots:
            count = b["quantity"]
            totals["lots"] += int(bool(b["id"]))
            if not b["location_id"]:
                totals["unplaced"] += count
            if count:
                by_place[(b["location_id"] or "-", b["location"] or "Senza ubicazione")] += count
            cost = price(b["purchase_unit_price"])
            currency = (b["purchase_currency"] or item["currency"] or "").strip().upper()
            if cost is None or not re.fullmatch("[A-Z]{3}", currency):
                totals["unpriced"] += count
            elif count:
                values[currency] += cost * count
        rows.append(dict(item, qty=qty, state=state, lots=lots))
    return dict(rows=rows, totals=totals, values_by_currency=sorted(values.items()),
                by_place=by_place.most_common(6), places=all_places, categories=category_options,
                threshold=threshold, states={"empty":"Esauriti", "low":"Scorta bassa", "ok":"Sopra soglia"})

def overview_metrics():
    """Unfiltered, one count per article. The caller holds a consistent snapshot."""
    from datetime import datetime, timedelta, timezone
    from werkzeug.datastructures import MultiDict

    now = datetime.now(timezone.utc)
    result = snapshot(MultiDict())
    rows, totals = result["rows"], result["totals"]
    alerts = sorted((r for r in rows if r["state"] != "ok"),
                    key=lambda r: (r["qty"], r["name"].casefold(), r["barcode"]))[:6]
    first = now.date() - timedelta(days=6)
    days = {str(first + timedelta(days=i)): [0, 0] for i in range(7)}
    # Count changes in balance only. Ignore price-only edits, opening balances
    # and transfers between locations which leave the overall quantity unchanged.
    for event in fetchall("""WITH deltas AS (
        SELECT created_at, reason,
               quantity-lag(quantity,1,0) OVER (PARTITION BY barcode ORDER BY id) AS delta
        FROM (SELECT * FROM inventory_history WHERE warehouse_id=:active_wh) inventory_history)
        SELECT substr(CAST(created_at AS TEXT),1,10) AS day,
          sum(CASE WHEN delta>0 THEN delta ELSE 0 END) AS received,
          sum(CASE WHEN delta<0 THEN -delta ELSE 0 END) AS issued
        FROM deltas WHERE reason <> 'apertura' AND CAST(created_at AS TEXT)>=:since
        GROUP BY substr(CAST(created_at AS TEXT),1,10)""", {"since": str(first)+" 00:00:00"}):
        if event["day"] in days:
            days[event["day"]] = [event["received"], event["issued"]]
    return dict(observed=now.strftime("%d/%m/%Y · %H:%M UTC"), count=len(rows), totals=totals,
                alerts=alerts, threshold=result["threshold"], places=result["by_place"],
                values=result["values_by_currency"], days=days, peak=max(max(v) for v in days.values()) or 1,
                received=sum(v[0] for v in days.values()), issued=sum(v[1] for v in days.values()))
