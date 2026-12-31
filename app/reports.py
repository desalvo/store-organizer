"""Stock observations and current inventory. Never infer earlier stock from today's lots."""
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
import re
import json

from . import db
from .database import fetchall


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
    for row in fetchall("SELECT * FROM article_categories"):
        groups[row["article_barcode"]].append(row["category_id"])
    for row in fetchall("SELECT * FROM article_batches ORDER BY batch_date,id"):
        batches[row["article_barcode"]].append(row)
    items, brands, codes, display = {}, set(), {}, {}
    code = db.resolve_article_code(code) if code else ""
    for a in fetchall("SELECT barcode,name,brand,currency,image_url,inventree_data FROM articles ORDER BY lower(name)"):
        key = a["barcode"]
        display[key] = json.loads(a["inventree_data"] or "{}").get("product_code") or key
        codes[display[key]] = a["name"]
        makers = db.brand_names(a)
        brands.update(makers)
        if (code and key != code) or (maker and maker not in makers) or (include and not include.intersection(groups[key])):
            continue
        items[key] = a
    events, currencies, latest = [], {"EUR"}, {}
    for event in fetchall("SELECT * FROM inventory_history ORDER BY created_at,id"):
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
        by_brand[a["brand"] or "Non indicato"] += qty
        by_stock[a["name"]+" · "+display[key]] += qty
        paths = sorted(names[g] for g in groups[key] if g in names)
        by_category[paths[0] if paths else "Senza categoria"] += qty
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
            by_location[batch["location"] or "Senza ubicazione"] += batch["quantity"]
            lots.append([display[key],a["name"],batch["id"],batch["batch_code"],batch["batch_date"],batch["location"],
                         batch["quantity"],batch["purchase_unit_price"],batch["purchase_currency"] or a["currency"] or "EUR",
                         batch["serial_numbers"]])
    rows.sort(key=lambda r:r["qty"])
    kpi = [("Articoli",len(items)),("Unità",stock),("Valore stimato · "+currency,f"{value:,.2f}"),
           ("Unità valorizzate",f"{known_units} / {stock}"),("Esauriti",zero),(f"Scorta da 1 a {threshold}",low),
           ("Lotti",len(lots)-1),("Senza prezzo · "+currency,missing),("Senza foto",no_photo)]
    charts = [("Giacenza · unità",plot(points,1)),(f"Prezzo medio · {currency}",plot(points,2))]
    if purchases:
        charts.append((f"Acquisti datati · prezzo per lotto · {currency}",plot(sorted(purchases),2)))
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
