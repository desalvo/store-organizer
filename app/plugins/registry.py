"""GitHub-hosted declarative extensions. Never import or execute downloaded code."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import time

import requests

from .. import db
from ..database import execute, fetchall
from ..metadata import APP_VERSION
from ..i18n import tr

ROOT = Path(__file__).resolve().parents[2] / "plugins"
ORIGIN = "https://raw.githubusercontent.com/desalvo/store-organizer/main/plugins/"
FIELDS = {"id","name","description","version","minimum","maximum"}
RULES = {"articoli":(8,{"all","low"}), "giacenze":(10,{"all","count","no-cost"}),
         "movimenti":(8,{"all","negative"})}
PROVIDER = {"wikidata_gtin":"wikidata", "barcodefinder_api":"barcodefinder",
            "shoppingscraper_gtin_free":"shoppingscraper","dynamsoft_upc_lookup":"dynamsoft",
            "eansearch_web":"eansearch","scanbot_ean_lookup":"scanbot","goupc_web":"goupc",
            "duckduckgo_instant_answer":"duckduckgo","google_web_search":"google_web"}


def enabled_key(info):
    if info["type"]=="import":
        return f"plugin.import.{info['name']}.enabled"
    return "provider."+PROVIDER.get(info["name"],info["name"])+".enabled"


def removed():
    return set(json.loads(db.get_config("plugin.removed","[]")))


def version(value):
    if not isinstance(value,str) or not re.fullmatch(r"\d{1,5}\.\d{1,5}\.\d{1,5}",value):
        raise ValueError(tr("Versione non valida."))
    return tuple(map(int,value.split(".")))


def compatible(item):
    return version(item["minimum"]) <= version(APP_VERSION) <= version(item["maximum"])


def download(name):
    with requests.get(ORIGIN+name, stream=True, timeout=(10,15), allow_redirects=False) as response:
        if response.status_code != 200:
            raise ValueError(tr("GitHub non disponibile."))
        body = bytearray()
        for block in response.iter_content(8192):
            body.extend(block)
            if len(body)>262144:
                raise ValueError(tr("Dimensione eccessiva."))
        return bytes(body)


def validate(entry):
    if (not isinstance(entry,dict) or set(entry) != FIELDS|{"sha256"} or
            not all(isinstance(s,str) and 0<len(s)<=500 for s in entry.values()) or
            not re.fullmatch("[a-z][a-z0-9-]{1,48}",entry["id"]) or
            not re.fullmatch("[0-9a-f]{64}",entry["sha256"]) or
            version(entry["minimum"]) > version(entry["maximum"])):
        raise ValueError(tr("Voce del catalogo non valida."))
    version(entry["version"])


def parse(body):
    payload = json.loads(body)
    if (not isinstance(payload,dict) or payload.get("schema")!=1
            or not isinstance(payload.get("plugins"),list) or len(payload["plugins"])>300):
        raise ValueError(tr("Catalogo non valido."))
    seen = set()
    for entry in payload["plugins"]:
        validate(entry)
        key = (entry["id"],entry["version"])
        if key in seen:
            raise ValueError(tr("Versione duplicata."))
        seen.add(key)
    return payload["plugins"]


def catalog(refresh=False):
    cached = db.get_config("plugin.catalog")
    checked = int(db.get_config("plugin.checked","0"))
    status = "Ultimo catalogo verificato"
    if refresh or not cached or checked < time.time()-3600:
        try:
            body = download("catalog.json")
            parse(body)
            cached = body.decode("utf-8")
            checked = int(time.time())
            with db.transaction():
                db.set_config("plugin.catalog",cached)
                db.set_config("plugin.checked",str(checked))
        except (requests.RequestException,ValueError,TypeError,RecursionError):
            status = "GitHub non raggiungibile o catalogo non valido. Copia locale"
    if not cached:
        cached = (ROOT/"catalog.json").read_bytes()
    entries = parse(cached)
    choices = {}
    for entry in sorted(entries,key=lambda e:(compatible(e),version(e["version"]))):
        choices[entry["id"]] = entry
    status = tr(status)
    if checked:
        status += datetime.fromtimestamp(checked,timezone.utc).strftime(" · %d/%m/%Y %H:%M UTC")
    return choices,status


def verify(entry, body):
    validate(entry)
    if not compatible(entry) or hashlib.sha256(body).hexdigest()!=entry["sha256"]:
        raise ValueError(tr("Pacchetto incompatibile o diverso dal catalogo."))
    data = json.loads(body)
    if (not isinstance(data,dict) or set(data)!=FIELDS|{"api","type","source","columns","rule"}
            or any(data[k]!=entry[k] for k in FIELDS) or data["type"]!="report" or data["api"]!=1
            or data["source"] not in RULES):
        raise ValueError(tr("Formato del plugin non supportato."))
    limit, rules = RULES[data["source"]]
    cols = data["columns"]
    if (data["rule"] not in rules or not isinstance(cols,list) or not 1<=len(cols)<=limit
            or not all(type(c) is int and 0<=c<limit for c in cols) or len(set(cols))!=len(cols)):
        raise ValueError(tr("Campi del plugin non validi."))
    return data


def package(entry):
    validate(entry)
    filename = entry["id"]+"-"+entry["version"]+".json"
    try:
        body = download(filename)
    except (requests.RequestException,ValueError):
        body = (ROOT/filename).read_bytes()
    verify(entry,body)
    return body.decode("utf-8")


def installed():
    result = {}
    for row in fetchall("SELECT value FROM app_config WHERE key LIKE 'extensions.%'"):
        obj = json.loads(row["value"])
        entry = obj["entry"]
        obj["compatible"] = compatible(entry)
        if obj["compatible"]:
            obj["data"] = verify(entry,obj["body"].encode())
        result[entry["id"]] = obj
    return result


def change(key, op, entry=None, body=None):
    from .workshop.store import put
    existing = installed().get(key)
    if (op == "update" and not existing) or (op == "install" and existing):
        raise ValueError(tr("Operazione non valida."))
    if existing and (existing["enabled"] or op=="enable"):
        put("activation",key,True)
    if existing and op in ("remove","update"):
        # Keep declarative packages for recovery without re-enabling or running them.
        put("extension_archive",key+"@"+existing["entry"]["version"],
            {k:existing[k] for k in ("entry","body")})
    if op in ("install","update"):
        verify(entry,body.encode())
        if key!=entry["id"] or (existing and version(existing["entry"]["version"])>=version(entry["version"])):
            raise ValueError(tr("Versione già installata o precedente."))
        obj = {"entry":entry,"body":body,"enabled":bool(existing and existing["enabled"])}
    elif existing and op=="remove":
        execute("DELETE FROM app_config WHERE key=:key",{"key":"extensions."+key})
        return
    elif existing and op in ("enable","disable") and (op=="disable" or existing["compatible"]):
        obj = {k:existing[k] for k in ("entry","body")}
        obj["enabled"] = op=="enable"
    else:
        raise ValueError(tr("Operazione non valida."))
    db.set_config("extensions."+key,json.dumps(obj,ensure_ascii=False))


def reports(exports,threshold):
    extra = {}
    for key, obj in installed().items():
        if not (obj["compatible"] and obj["enabled"]):
            continue
        data = obj["data"]
        rule = data["rule"]
        result = []
        for i,row in enumerate(exports[data["source"]]):
            if i and ((rule=="low" and row[4]>threshold) or (rule=="no-cost" and row[7])
                      or (rule=="negative" and (row[4] or 0)>=0)):
                continue
            fields = [row[c] for c in data["columns"]]
            if rule=="count":
                fields.extend(["Quantità rilevata","Note"] if not i else ["",""])
            result.append(fields)
        if rule=="count":
            result[1:] = sorted(result[1:],key=lambda row:str(row[0]))
        extra["plugin-"+key] = result
    return extra


def updates():
    """Admin-only polling. Share an hourly refresh lease across browser tabs and replicas."""
    from .. import maintenance
    now = int(time.time())
    checked = int(db.get_config("plugin.checked", "0"))
    if checked <= now - 3600 and int(db.get_config("plugin.poll", "0")) <= now - 600:
        with db.transaction():
            maintenance.lock()
            refresh = int(db.get_config("plugin.poll", "0")) <= now - 600
            if refresh:
                db.set_config("plugin.poll", str(now))
        if refresh:
            catalog(refresh=True)
    data = db.get_config("plugin.catalog") or (ROOT / "catalog.json").read_text()
    entries = parse(data)
    installed_now = installed()
    result = []
    for key, obj in installed_now.items():
        current = obj["entry"]["version"]
        choices = [e for e in entries if e["id"] == key and version(e["version"]) > version(current)]
        if choices:
            item = max(choices, key=lambda e: (compatible(e), version(e["version"])))
            result.append(dict(id=key, name=item["name"], current=current, version=item["version"],
                               ready=compatible(item)))
    bundled = json.loads(data).get("bundled", {})
    if isinstance(bundled, dict):
        for key, value in bundled.items():
            if (isinstance(value, str) and re.fullmatch(r"\d{1,5}\.\d{1,5}\.\d{1,5}", value)
                    and re.fullmatch(r"[a-z][a-z0-9_]{1,48}", key) and version(value) > version(APP_VERSION)):
                from .workshop.store import MODULES, read
                if key in MODULES and read("module", key) in ("enabled", "disabled"):
                    result.append(dict(id=key, name=tr(MODULES[key]), current=APP_VERSION, version=value, ready=False))
    return result
