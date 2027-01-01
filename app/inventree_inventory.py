"""InvenTree inventory snapshots. Read remote pages before taking any store locks."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, replace
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re
from pathlib import Path
import tempfile
from urllib.parse import urljoin, urlsplit, unquote

import requests

from . import db, labels, locations as places, profiles
from .database import execute, fetchall, transaction
from .catalog import Article, normalize_barcode
from .inventree_import import _article_from_inventree_part, _first, read_pages, media_files, is_blank_image, product_code, technical_code
from .i18n import tr


def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def key(value):
    if isinstance(value, dict):
        value = value.get("pk", value.get("id"))
    return "" if value is None else str(value)


def detail(row, name):
    obj = row.get(name + "_detail") or row.get(name)
    return obj if isinstance(obj, dict) else {}


def path(row, field, fallback=None):
    nodes = row.get(field + "_path") or []
    names = [_first(node, "name") for node in nodes if isinstance(node, dict)]
    data = detail(row, field) or fallback or {}
    return _first(data, "pathstring") or " / ".join(names) or _first(data, "name")


def company(row, role, companies):
    ref = key(row.get(role))
    name = _first(detail(row, role), "name") or companies.get(ref, "") or _first(row, role + "_name")
    return name or (role.capitalize() + " #" + ref if ref else "")


def related(rows, role, companies):
    result = defaultdict(list)
    for row in rows:
        number = "MPN" if role == "manufacturer" else "SKU"
        entry = {"name": company(row, role, companies), "code": _first(row, number, number.lower())}
        entries = result[key(row.get("part"))]
        if any(entry.values()) and entry not in entries:
            entries.append(entry)
    return result


def technical_data(row):
    params = []
    for param in row.get("parameters") or []:
        if isinstance(param, dict):
            template = detail(param, "template")
            label = _first(template, "name") or _first(param, "name", "template")
            data = _first(param, "data", "data_numeric", "value")
            if label and data:
                params.append({"name": label, "value": data, "unit": _first(template, "units")})
    return params


def stock_record(row, locations):
    try:
        quantity = Decimal(str(row.get("quantity")))
        if not quantity.is_finite() or quantity < 0 or quantity > 2147483647:
            raise ValueError
    except (InvalidOperation, ValueError):
        raise ValueError(tr("Quantità InvenTree non valida o fuori intervallo. Nessun dato scritto.")) from None
    if not quantity or row.get("in_stock") is False:
        return None
    loc = key(row.get("location"))
    return dict(pk=key(row.get("pk")), quantity=format(quantity.normalize(), "f"),
                location=path(row, "location", locations.get(loc)) or ("#" + loc if loc else ""),
                batch_code=_first(row, "batch"), serial_numbers=_first(row, "serial"),
                batch_date=_first(row, "stocktake_date", "creation_date")[:10],
                purchase_unit_price=_first(row, "purchase_price"), currency=_first(row, "purchase_price_currency"),
                expiry=_first(row, "expiry_date"), status=_first(row, "status_text"), sku=_first(row, "SKU"),
                mpn=_first(row, "MPN"), packaging=_first(row, "packaging"))


@dataclass
class Entry:
    article: Article
    metadata: dict
    photos: list
    stock: list | None
    load: bool = False
    former: str = ""


@dataclass
class Inventory:
    origin: str
    entries: list
    pages: int
    warnings: list
    stock: bool
    photos: bool
    skipped: int
    places: dict
    producers: dict
    catalog: bool = False


def manufacturer_directory(companies, relations, photos):
    by_id = {key(c["pk"]): c for c in companies if c.get("pk")}
    by_name = {_first(c, "name"): c for c in companies}
    records = [c for c in companies if c.get("is_manufacturer")]
    for item in relations:
        inline = detail(item, "manufacturer")
        ref = key(item.get("manufacturer") or inline)
        name = _first(inline, "name") or _first(item, "manufacturer_name")
        record = {"name": name, **inline}
        record.update({k:v for k,v in by_id.get(ref, by_name.get(name, {})).items() if v not in (None, "")})
        records.append(record)
    result = {}
    for c in records:
        name = _first(c, "name")
        if not name:
            continue
        address = c.get("primary_address") or c.get("address") or {}
        if isinstance(address, list):
            address = next(iter(address), {})
        addr = address if isinstance(address, dict) else {}
        description = ", ".join(str(addr[k]) for k in (
            "line1","line2","postal_code","postal_city","province","country") if addr.get(k))
        roles = [label for field,label in (("is_supplier","Fornitore"),("is_customer","Cliente"),
                                           ("is_internal","Interno")) if c.get(field)]
        profile = {k:_first(c,k) for k in ("description","contact","phone","email","currency","tax_id",
                                          "notes","parts_manufactured","parts_supplied")}
        profile.update(address=description or (address if isinstance(address,str) else ""),
                       roles=", ".join(["Produttore", *roles]), source_id=key(c.get("pk")),
                       status=("Attivo" if c["active"] else "Inattivo") if "active" in c else "",
                       tags=", ".join(str(t) for t in (c.get("tags") or [])) if isinstance(c.get("tags"),list) else _first(c,"tags"),
                       parameters="\n".join(f"{p['name']} · {p['value']} {p['unit']}".strip() for p in technical_data(c)))
        for k in ("phone","email"):
            profile[k] = profile[k] or _first(addr,k)
        record = result.setdefault(name, dict(profile={}, website="", source="", images=[]))
        record["profile"].update({k:v for k,v in profile.items() if v})
        for column, keys in (("website", ("website","website_url","url")), ("source", ("link","source_url"))):
            record[column] = profiles.web_link(_first(c, *keys)) or record[column]
        if photos:
            images = media_files(c, "image", "logo", "logo_url", "image_url", "thumbnail")
            record["images"] = list(dict.fromkeys(record["images"] + images))
    return result


def location_directory(records, stock, parts):
    """Use complete paths, including empty bins. Fall back to embedded details on reduced APIs."""
    by_id = {key(r["pk"]): dict(r) for r in records if r.get("pk")}
    for row in by_id.values():
        if not _first(row, "pathstring"):
            names, seen, node = [], set(), row
            while node and key(node) not in seen:
                seen.add(key(node))
                names.append(_first(node,"name"))
                node = by_id.get(key(node.get("parent")))
            row["pathstring"] = " / ".join(reversed(list(filter(None,names))))
    result = {}
    def include(label, ref, item):
        if not label:
            return
        notes = "\n".join(dict.fromkeys(_first(item,k) for k in ("description","notes") if _first(item,k)))
        values = places.from_label(label, notes)
        previous = result.get(values["norm"])
        if previous and previous["ref"] and ref and previous["ref"] != ref:
            raise ValueError(tr('Percorso duplicato in InvenTree: {}. Controlla le ubicazioni.', label))
        if not previous or (ref and not previous["ref"]):
            result[values["norm"]] = dict(values=values, ref=ref)
    for ref, row in by_id.items():
        include(_first(row,"pathstring","name"), ref, row)
    for field, rows in (("location",stock), ("default_location",parts)):
        for row in rows:
            inline = detail(row,field)
            ref = key(row.get(field) or inline)
            label = _first(by_id.get(ref,{}),"pathstring") or path(row,field) or ("#" + ref if ref else "")
            if label:
                row[field+"_detail"] = dict(inline, pathstring=label)
                include(label, ref, inline)
    return by_id, result


def directory_plan(inventory, mode):
    producers = {b["name"]: b for b in fetchall("SELECT name,website_url,source_url,logo_url,profile_data FROM (SELECT * FROM brands WHERE warehouse_id=:active_wh) brands")
                 if b["name"] in inventory.producers} if inventory.producers else {}
    locations = fetchall("SELECT * FROM (SELECT * FROM locations WHERE warehouse_id=:active_wh) locations ORDER BY uid") if inventory.places else []
    logos = {name: record["images"] for name,record in inventory.producers.items()
             if record["images"] and not producers.get(name,{}).get("logo_url")
             and not (mode == "new" and name in producers)}
    return producers, locations, logos


def import_places(inventory, mode):
    linked = {}
    for norm, item in inventory.places.items():
        external = fingerprint([inventory.origin, item["ref"]]) if item["ref"] else None
        place = places.ensure(item["values"], external, enrich=mode != "new")
        linked[norm] = place["uid"]
    return linked


def import_producers(inventory, mode, existing, logos, directory, url, moved):
    for name, item in inventory.producers.items():
        old = existing.get(name, {})
        if old and mode == "new":
            continue
        logo = old.get("logo_url") or ""
        if logos.get(name):
            target = directory / ("maker-" + logos[name].name)
            logos[name].rename(target)
            moved.append(target)
            logo = url(target.name)
        website = old.get("website_url") or item["website"]
        source = old.get("source_url") or item["source"]
        if mode == "update":
            website = item["website"] or website
            source = item["source"] or source
        execute("""INSERT INTO brands(warehouse_id, name,website_url,logo_url,source_url)
                   VALUES(:active_wh, :name,:website,:logo,:source) ON CONFLICT(warehouse_id,name) DO UPDATE SET
                   website_url=EXCLUDED.website_url, logo_url=EXCLUDED.logo_url,
                   source_url=EXCLUDED.source_url, updated_at=CURRENT_TIMESTAMP""",
                dict(name=name, website=website, logo=logo, source=source))
        profiles.save(name, old, item["profile"], fill=mode == "fill")
        if logo:
            execute("""UPDATE articles SET brand_image_url=:logo WHERE warehouse_id=:active_wh AND brand=:name AND coalesce(brand_image_url,'')=''""",
                    dict(name=name, logo=logo))


def read_inventory(base, token, stock, photos, *, catalog=False):
    stock = stock and not catalog
    base = base.rstrip("/")
    parts, pages = read_pages(base, token, "part", options="" if catalog else (
        "&category_detail=true&location_detail=true&path_detail=true&parameters=true&template_detail=true"))
    warnings = []

    def optional(resource, options=""):
        if catalog:
            return []
        rows, _ = read_pages(base, token, resource, options=options, optional=True)
        if rows is None:
            warnings.append(f"Accesso mancante a /api/{resource}/. Verifica versione e permessi.")
        return rows

    makers = optional("company/part/manufacturer", "&manufacturer_detail=true&part_detail=false") or []
    vendors = optional("company/part", "&supplier_detail=true&manufacturer_detail=true&part_detail=false") or []
    company_rows = optional("company", "&address_detail=true&parameters=true") or []
    producers = manufacturer_directory(company_rows, makers + vendors, photos)
    companies = {key(c["pk"]): _first(c, "name") for c in company_rows if c.get("pk")}
    by_maker = related(makers, "manufacturer", companies)
    by_vendor = related(vendors, "supplier", companies)
    for item in vendors:
        pk = key(item.get("part"))
        if not by_maker[pk] and detail(item, "manufacturer"):
            by_maker[pk].append({"name": company(item, "manufacturer", companies), "code": _first(item, "MPN")})
    categories = {}
    if any(p.get("category") and not detail(p, "category") for p in parts):
        categories = {key(c["pk"]): c for c in optional("part/category") or [] if c.get("pk")}
    rows = optional("stock", "&in_stock=true&location_detail=true&path_detail=true&part_detail=false") if stock else None
    locations, directory = location_directory(optional("stock/location") or [], rows or [], parts) if not catalog else ({}, {})
    by_part = defaultdict(list)
    for row in rows or []:
        pk = key(row.get("part"))
        if not pk or not key(row.get("pk")):
            raise ValueError(tr("Riga di giacenza priva di identificativo o parte. Importazione annullata."))
        record = stock_record(row, locations)
        if record:
            by_part[pk].append(record)
    entries, skipped = [], 0
    for part in parts:
        pk = key(part.get("pk"))
        if not pk and not catalog:
            raise ValueError(tr("Identificativo parte mancante. Scegli Solo catalogo per un’API ridotta."))
        category = categories.get(key(part.get("category")), {})
        if category and not detail(part, "category"):
            part["category_detail"] = category
        if not _first(part,"MPN","mpn"):
            part["MPN"] = next((m["code"] for m in by_maker[pk] if m["code"]), "")
        if not _first(part,"SKU","sku"):
            part["SKU"] = next((m["code"] for m in by_vendor[pk] if m["code"]), "")
        raw, kind = product_code(part)
        article = _article_from_inventree_part(part, base)
        if not article:
            skipped += 1
            continue
        if not pk:
            pk = "code:" + article.barcode
        manufacturer = next((m["name"] for m in by_maker[pk] if m["name"]), "")
        article = replace(article, brand=article.brand or manufacturer, image_url="", brand_image_url="")
        metadata = dict(part=pk, product_code=raw, code_source=kind,
                        technical=technical_code(part),
                        identifiers=sorted(set(_first(rec,k) for k in ("barcode","gtin","ean","upc","isbn")
                            for rec in (part,part.get("metadata") or {}) if isinstance(rec,dict) and
                            isinstance(rec.get(k),(str,int)) and _first(rec,k))),
                        ipn=_first(part, "IPN", "ipn"), revision=_first(part, "revision"),
                        category=path(part, "category") or article.category, units=_first(part, "units"),
                        minimum=_first(part, "minimum_stock"), keywords=_first(part, "keywords"),
                        default_location=path(part, "default_location", locations.get(key(part.get("default_location")))),
                        manufacturers=by_maker[pk], suppliers=by_vendor[pk], parameters=technical_data(part))
        hierarchy = [_first(node, "name") for node in part.get("category_path") or [] if isinstance(node, dict)]
        if hierarchy and all(hierarchy) and hierarchy[-1] == article.category:
            metadata["hierarchy"] = hierarchy
        media = media_files(part, "image", "image_url", "thumbnail") if photos else []
        entries.append(Entry(article, metadata, list(dict.fromkeys(filter(None, media))),
                             sorted(by_part[pk], key=lambda x: x["pk"]) if rows is not None else None))
    return Inventory(base, entries, pages, warnings, stock, photos, skipped, directory, producers, catalog)


def _merge(article, current, mode):
    if not current:
        return replace(article, name=article.name or "InvenTree Part")
    keep = {}
    for field in ("brand", "category", "description", "price", "name", "brand_image_url", "image_url"):
        previous = current.get(field)
        if field == "image_url" and current["source"] == "InvenTree" and is_blank_image(previous):
            continue
        if previous and (not getattr(article, field) or mode == "fill"):
            keep[field] = previous
    if not article.price or "price" in keep:
        keep["currency"] = current["currency"] or article.currency
    return replace(article, **keep)


def _media_url(base, value):
    """Only InvenTree media on the configured host, even behind TLS termination."""
    origin = urlsplit(base)
    if not value or is_blank_image(value) or "\\" in value or any(ord(c)<32 for c in value):
        return None
    if value.startswith(("part_images/", "company_images/", "thumbnails/")):
        value = "media/" + value
    try:
        dest = urlsplit(urljoin(base+"/",value))
    except ValueError:
        return None
    path = unquote(dest.path)
    if (dest.netloc != origin.netloc or dest.username is not None or dest.fragment
            or (dest.scheme!=origin.scheme and not (dest.scheme=="http" and origin.scheme=="https"))
            or any(c in path for c in ("\\","%")) or ".." in path.split("/")
            or not path.startswith((origin.path+"/media/","/media/"))):
        return None
    return dest._replace(scheme=origin.scheme).geturl()


# Older records sometimes contain an image link, including markdown, as description.
_MEDIA = re.compile(r"""(?P<link>https?://[^\s<>"'()]+|(?<![\w/])(?:(?:/[\w.-]+)*/)?media/[^\s<>"'()]+)""", re.I)


def references(base, description):
    for match in _MEDIA.finditer(description or ""):
        value = match["link"].rstrip(".,;")
        if _media_url(base,value) and urlsplit(value).path.lower().endswith((".png",".jpg",".jpeg",".webp")):
            yield value


def clean_description(text, links):
    for link in links:
        if link in text:
            text = re.sub(r"!\[[^\]\n]*\]\("+re.escape(link)+r"\)","",text)
            text = re.sub(r"""<img\b[^>]*?src=["']""" + re.escape(link) + r"""["'][^>]*>""", "", text, flags=re.I)
            text = text.replace(link,"")
    return text.strip()


def _move_code(old, new):
    # The migration shares the inventory write transaction and stock locks.
    from .plugins.workshop.store import move_identity
    move_identity(old, new)
    params = {"old":old, "new":new}
    execute("UPDATE batch_documents SET article_barcode=:new WHERE warehouse_id=:active_wh AND article_barcode=:old AND batch_id IN "
            "(SELECT id FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches WHERE article_barcode=:old)",params)
    execute("UPDATE article_categories SET article_barcode=:new WHERE warehouse_id=:active_wh AND article_barcode=:old",params)
    execute("UPDATE article_batches SET article_barcode=:new WHERE warehouse_id=:active_wh AND article_barcode=:old",params)
    execute("UPDATE inventory_history SET barcode=:new WHERE warehouse_id=:active_wh AND barcode=:old",params)
    execute("UPDATE articles SET barcode=:new WHERE warehouse_id=:active_wh AND barcode=:old",params)

def prepare(inventory, mode):
    """Match the original part even after a change of IPN. Never merge by name."""
    local = {r["barcode"]: r for r in fetchall(
        "SELECT barcode,name,brand,category,description,price,currency,provenance,image_url,brand_image_url,"
        "source,quantity,inventree_data FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) articles")}
    source = fingerprint(inventory.origin)
    ids = {}
    for code, row in local.items():
        data = json.loads(row.pop("inventree_data") or "{}")
        row["imported"] = data
        if data.get("source") == source:
            ids[data["part"]] = code
    batches = defaultdict(list)
    for row in fetchall("SELECT id,article_barcode,quantity,batch_date,batch_code,location,serial_numbers,"
                        "notes,purchase_unit_price FROM (SELECT * FROM article_batches WHERE warehouse_id=:active_wh) article_batches ORDER BY id"):
        batches[row["article_barcode"]].append(row)
    summary = dict(created=0, updated=0, preserved=0, skipped=inventory.skipped, pages=inventory.pages,
                   sample=[], renamed=0, fallback=0, warnings=list(inventory.warnings), units=0, batches=0, protected=0,
                   fractional=0, photos=0, manufacturers=0, suppliers=0, locations=0)
    changes, revision, codes, products = [], [], set(), set()
    for entry in inventory.entries:
        data = dict(entry.metadata, source=source)
        candidate = entry.article.barcode
        technical = data["technical"]
        legacy = local.get(technical)
        existing = ids.get(data["part"])
        if not existing and legacy and legacy["source"]=="InvenTree" and not legacy["imported"]:
            existing = technical
        if not existing:
            # Older versions preferred EAN and barcode even for parts with IPN.
            old_keys = {normalize_barcode(value) for value in data["identifiers"]}
            matches = [k for k in old_keys if k in local and local[k]["source"]=="InvenTree"
                       and not local[k]["imported"]]
            if len(matches)==1:
                existing = matches[0]
        code = existing or candidate
        current = local.get(code)
        previous = current["imported"] if current else {}
        # A partial or catalogue-only read must not demote a known manufacturer code.
        priority = ("IPN", "MPN", "SKU", "GTIN", "InvenTree")
        if (previous.get("product_code") and previous.get("code_source") in priority
                and priority.index(data["code_source"]) > priority.index(previous["code_source"])):
            data.update(product_code=previous["product_code"], code_source=previous["code_source"])
            candidate = normalize_barcode(data["product_code"])
        if candidate in products or (existing and code != candidate and candidate in local and mode != "new"):
            raise ValueError(tr('{} già in uso. Nessuna scheda unita.', candidate))
        products.add(candidate)
        rename = (code!=candidate and mode!="new" and
                  (code==technical or (previous.get("code_source")=="InvenTree" and data["code_source"]!="InvenTree")))
        target = candidate if rename else code
        if rename and db.fetchone("SELECT id FROM (SELECT * FROM inventory_history WHERE warehouse_id=:active_wh) inventory_history WHERE barcode=:target LIMIT 1",
                                  {"target": target}):
            raise ValueError(tr('{} già in uso o presente nello storico. Nessuna scheda unita.', target))
        if target in codes or code in codes:
            raise ValueError(tr('Codice duplicato dopo la normalizzazione ({}). Correggi i dati in InvenTree.', target))
        codes.update((target,code))
        revision.append((asdict(entry), current, batches[code]))
        if current:
            if previous and (previous.get("source"), previous.get("part")) != (source, data["part"]):
                raise ValueError(tr('{} è già associato a una parte diversa. Nessun dato scritto.', code))
            if mode == "new" or (mode == "fill" and not previous and current["source"] != "InvenTree"):
                summary["preserved"] += 1
                continue
        article = _merge(replace(entry.article, barcode=target), current, mode)
        if rename:
            summary["renamed"] += 1
        if data["code_source"] == "InvenTree":
            summary["fallback"] += 1
        aliases = previous.get("aliases",[]) + data["identifiers"] + [data["technical"],data["product_code"],code]
        data["aliases"] = sorted({normalize_barcode(k) for k in aliases if k} - {target,""})
        photos = []
        if inventory.photos and not article.image_url.startswith("/uploads/"):
            photos = list(entry.photos)
            photos.extend(references(inventory.origin,entry.article.description))
            if current and current["source"]=="InvenTree":
                photos.extend(references(inventory.origin,current["description"]))
                if _media_url(inventory.origin,current["image_url"]):
                    photos.append(current["image_url"])
            photos = list(dict.fromkeys(photos))
        summary["photos"] += bool(photos)
        summary["updated" if current else "created"] += 1
        for field in ("manufacturers", "suppliers", "parameters"):
            if not data[field] and previous.get(field):
                data[field] = previous[field]
        summary["manufacturers"] += bool(data["manufacturers"] or article.brand)
        summary["suppliers"] += bool(data["suppliers"])
        load = False
        amount = 0
        if entry.stock is not None:
            data["stock"] = entry.stock
        if entry.stock:
            quantities = [Decimal(r["quantity"]) for r in entry.stock]
            amount = sum(quantities)
            if any(q != q.to_integral_value() for q in quantities) or amount > 2147483647:
                summary["fractional"] += 1
            elif previous.get("received") or batches[code] or (current and current["quantity"]):
                summary["protected"] += 1
            else:
                load = True
                summary["units"] += int(amount)
                summary["batches"] += len(entry.stock)
                summary["locations"] += sum(bool(r["location"]) for r in entry.stock)
        data["received"] = bool(previous.get("received") or load)
        data = {**previous, **data}
        changes.append(Entry(article, data, photos, entry.stock, load, code if rename else ""))
        if len(summary["sample"]) < 10:
            summary["sample"].append(dict(code=data["product_code"], code_source=data["code_source"], renamed=rename, name=article.name, update=bool(current),
                                          previous=current["name"] if current else "", brand=article.brand,
                                          quantity=int(amount) if load else 0,
                                          stock_preserved=bool(amount and not load),
                                          location=next((r["location"] for r in entry.stock or [] if r["location"]), "")))
    producers, locations, logos = directory_plan(inventory, mode)
    summary.update(location_count=len(inventory.places), producer_count=len(inventory.producers), logos=len(logos))
    from .database import warehouse_id
    summary["revision"] = fingerprint([warehouse_id(), source, mode, inventory.catalog, inventory.stock, inventory.photos, inventory.skipped,
                                       inventory.warnings, revision, inventory.places, inventory.producers,
                                       producers, locations])
    return changes, summary


def _photo(base, token, urls, directory):
    """Copy only bounded same-origin raster images. No redirects, userinfo or token in saved files."""
    import cv2
    for relative in urls:
        try:
            url = _media_url(base,relative)
            if not url:
                continue
            with requests.get(url, headers={"Authorization": "Token " + token, "Accept": "image/*"},
                              timeout=(4, 12), stream=True, allow_redirects=False) as response:
                if response.status_code != 200:
                    continue
                content = bytearray()
                for chunk in response.iter_content(65536):
                    content.extend(chunk)
                    if len(content) > labels.MAX_BYTES:
                        raise ValueError
            image = labels._resize(labels._decode(bytes(content)), 2200)
            ok, jpeg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 92])
            if not ok or jpeg.size > labels.MAX_BYTES:
                continue
            with tempfile.NamedTemporaryFile(dir=directory, suffix=".jpg", delete=False) as output:
                output.write(jpeg.tobytes())
                return Path(output.name)
        except (ValueError, requests.RequestException, cv2.error):
            continue
    return None


def _category_chain(entry):
    """Reuse a matching path. Never reparent existing local categories with the same leaf name."""
    names = entry.metadata.get("hierarchy") or []
    if not names or names[-1] != entry.article.category:
        return None
    parent = None
    for name in names:
        parent = db.ensure_category(name, parent)
    return parent


def _save_entry(entry, linked):
    article = entry.article
    if entry.former:
        _move_code(entry.former,article.barcode)
    leaf = _category_chain(entry)
    old = db.fetchone("SELECT raw_payload,category,source,inventree_data FROM (SELECT * FROM inventory_articles WHERE warehouse_id=:active_wh) articles WHERE barcode=:code", {"code": article.barcode})
    db.upsert_article(article, source="InvenTree", raw_payload=old["raw_payload"] if old else None, category_id=leaf)
    search = [entry.metadata.get(k, "") for k in ("ipn", "product_code", "category", "keywords", "default_location")]
    search.extend(entry.metadata["aliases"] + entry.metadata["identifiers"])
    for field in ("manufacturers", "suppliers", "parameters"):
        search.extend(str(value) for item in entry.metadata.get(field, []) for value in item.values())
    execute("UPDATE articles SET inventree_data=:data,inventree_search=:terms WHERE warehouse_id=:active_wh AND barcode=:code",
            {"data": json.dumps(entry.metadata, ensure_ascii=False), "code": article.barcode,
             "terms": " ".join(search)})
    for maker in entry.metadata.get("manufacturers", []):
        if maker["name"]:
            execute("INSERT INTO brands (warehouse_id, name) VALUES (:active_wh, :name) ON CONFLICT(warehouse_id,name) DO NOTHING", {"name": maker["name"]})
    if article.category:
        cid = leaf or db.ensure_category(article.category)
        links = fetchall("SELECT c.id,c.name,c.parent_id FROM (SELECT * FROM categories WHERE warehouse_id=:active_wh) c JOIN (SELECT * FROM article_categories WHERE warehouse_id=:active_wh) a ON c.id=a.category_id "
                         "WHERE a.article_barcode=:code", {"code": article.barcode})
        if cid and cid not in [r["id"] for r in links]:
            exclude = {"Senza categoria"}
            if leaf and (not old or (old["source"] == "InvenTree" and not old["inventree_data"]
                                     and old["category"] == article.category and len(links) == 1)):
                exclude.add(article.category)
            db.assign_article_categories(article.barcode, [r["id"] for r in links if r["parent_id"] or r["name"] not in exclude] + [cid])
    if not entry.load:
        return
    for s in entry.stock:
        notes = [f"InvenTree #{s['pk']}"]
        for field, title in (("expiry", "Scadenza"), ("currency", "Valuta"), ("status", "Stato"),
                             ("sku", "SKU"), ("mpn", "MPN"), ("packaging", "Confezione")):
            if s[field]:
                notes.append(title + " " + s[field])
        db.create_article_batch(article.barcode, int(Decimal(s["quantity"])), s["batch_date"],
                                s["serial_numbers"], " · ".join(notes), s["batch_code"],
                                s["purchase_unit_price"], location_id=linked.get(places.normalize(s["location"]), ""),
                                purchase_currency=s["currency"])


class Changed(Exception):
    pass


def apply_inventory(inventory, mode, token, revision, directory, public_url, audit, logo_dir, logo_url):
    """Stage downloads outside the database lock and recheck all reviewed state before writing."""
    with transaction(snapshot=True):
        changes, summary = prepare(inventory, mode)
        existing, _, logo_targets = directory_plan(inventory, mode)
    if revision is None and inventory.catalog:
        revision = summary["revision"]
    if not revision or revision != summary["revision"]:
        raise Changed
    descriptions = {entry.metadata["part"]: entry.article.description for entry in inventory.entries}
    from .warehouse_catalog import review_import
    reused = review_import(entry.article.barcode for entry in changes if not entry.former)
    targets = {entry.article.barcode: entry.photos for entry in changes
               if entry.photos and entry.article.barcode not in reused}
    moved = []
    with tempfile.TemporaryDirectory(dir=directory) as work:
        with ThreadPoolExecutor(max_workers=4) as pool:
            photos = dict(zip(targets, pool.map(lambda urls: _photo(inventory.origin, token, urls, work),
                                                targets.values())))
            logos = dict(zip(logo_targets, pool.map(lambda urls: _photo(inventory.origin, token, urls, work),
                                                     logo_targets.values())))
        try:
            with transaction() as conn:
                if conn.dialect.name == "postgresql":
                    conn.exec_driver_sql("LOCK TABLE articles, locations, article_batches, brands IN EXCLUSIVE MODE")
                changes, summary = prepare(inventory, mode)
                if revision != summary["revision"]:
                    raise Changed
                linked = import_places(inventory, mode)
                for entry in changes:
                    file = photos.get(entry.article.barcode)
                    if file:
                        target = directory / ("inventree-" + file.name)
                        file.rename(target)
                        moved.append(target)
                        entry.article = replace(entry.article, image_url=public_url(target.name))
                    if entry.article.image_url.startswith("/uploads/article-images/"):
                        description = entry.article.description
                        cleaned = clean_description(description, references(inventory.origin, description))
                        if not cleaned:
                            source = descriptions[entry.metadata["part"]]
                            cleaned = clean_description(source, references(inventory.origin, source))
                        entry.article = replace(entry.article, description=cleaned)
                    _save_entry(entry, linked)
                    if entry.former:
                        audit("inventree_product_code",entry.article.barcode,"codice tecnico sostituito")
                summary["copied"] = len(moved)
                import_producers(inventory, mode, existing, logos, logo_dir, logo_url, moved)
                summary["logos_copied"] = len(moved) - summary["copied"]
                audit("inventree_import", str(len(changes)), f"batches={summary['batches']} photos={len(moved)} "
                      f"locations={len(linked)} producers={len(inventory.producers)}")
        except Exception:
            for file in moved:
                file.unlink(missing_ok=True)
            raise
    summary["photo_failures"] = [code for code, file in photos.items() if not file]
    summary["logo_failures"] = [name for name, file in logos.items() if not file]
    return dict(imported=len(changes), **summary)
