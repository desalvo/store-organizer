"""Read-only search. A transcript never becomes a write request."""

from collections import Counter
import math
import os
import re
import unicodedata

from ... import db, locations, stock_codes
from ...i18n import tr
from .store import article, clean, fail, records, read, put
from .services import remote

UNITS = {
    "µf": ("F", 1e-6),
    "uf": ("F", 1e-6),
    "nf": ("F", 1e-9),
    "pf": ("F", 1e-12),
    "mf": ("F", 1e-3),
    "f": ("F", 1),
    "mm": ("m", 0.001),
    "cm": ("m", 0.01),
    "m": ("m", 1),
    "v": ("V", 1),
    "mv": ("V", 0.001),
    "kv": ("V", 1000),
    "a": ("A", 1),
    "ma": ("A", 0.001),
    "w": ("W", 1),
    "kw": ("W", 1000),
    "ohm": ("Ω", 1),
    "ω": ("Ω", 1),
    "kohm": ("Ω", 1000),
    "kω": ("Ω", 1000),
    "mω": ("Ω", 1e-3),
    "mohm": ("Ω", 1e-3),
    "megaohm": ("Ω", 1e6),
    "megaampere": ("A", 1e6),
    "megawatt": ("W", 1e6),
    "mw": ("W", 1e-3),
    "milliwatt": ("W", 1e-3),
    "hz": ("Hz", 1),
    "khz": ("Hz", 1000),
    "mhz": ("Hz", 1e6),
    "ghz": ("Hz", 1e9),
    "g": ("g", 1),
    "kg": ("g", 1000),
    "ml": ("l", 0.001),
    "l": ("l", 1),
}
WORDS = {
    "volt": "v",
    "volts": "v",
    "microfarad": "uf",
    "microfarads": "uf",
    "millimetri": "mm",
    "millimeters": "mm",
    "ampere": "a",
    "kiloohm": "kohm",
    "watt": "w",
    "millimetres": "mm",
}
OPS = {
    "=": lambda a, b: math.isclose(a, b),
    ">=": lambda a, b: a >= b or math.isclose(a, b),
    "<=": lambda a, b: a <= b or math.isclose(a, b),
    ">": lambda a, b: a > b and not math.isclose(a, b),
    "<": lambda a, b: a < b and not math.isclose(a, b),
}
NUM = re.compile(
    r"(?<![\w.,])([<>]=?|=)?\s*(\d{1,12}(?:[.,]\d+)?)\s*("
    + "|".join(map(re.escape, UNITS))
    + r")(?![a-z])"
)
STOP = set(
    """quanto quanti quanta dove trovo trova cerca cerca i le lo il la gli l di da a del della dei degli delle un una uno per
in al nel nello nella sul con sono ho quanti quante ne mi mostri mostrami cosa c e disponibili cassetto cassetti
categoria ubicazione che serve usare si su lunghi lunghe lunghezza codice seriale
find where are is show me of at in how many do have the a to with for serial drawer
ou se trouvent cherche chercher les des du la le combien dans tiroir de pour et
wo sind ist ich suche suchen zeige mir der die das im fur mit schublade""".split()
)
CONCEPTS = [
    "rele relay relais interruttore commutare commutazione switch carico",
    "capacitor capacitors condensatore condensatori condensateur kondensator filtrare livellare disaccoppiare",
    "resistor resistore resistenza resistenze widerstand resistance limitare corrente",
    "vite viti screw schraube vis fissare avvitare",
    "sonda sensore sensor temperatura termometro probe thermometer",
    "pinza pinze pliers zange pince afferrare crimpare",
    "multimetro tester misurare tensione voltmetro multimeter",
    "alimentatore alimentazione alimentare power supply netzteil",
    "convertitore adattatore converter adapter convertire",
]
DIGITS = (
    "zero uno due tre quattro cinque sei sette otto nove",
    "zero one two three four five six seven eight nine",
    "zero un deux trois quatre cinq six sept huit neuf",
    "null eins zwei drei vier funf sechs sieben acht neun",
)


def fold(text):
    return "".join(
        c for c in unicodedata.normalize("NFD", str(text).casefold()) if not unicodedata.combining(c)
    )


def normalize(text, aliases=""):
    # Preserve case-sensitive SI prefixes before folding natural language.
    for pattern, unit in ((r"M(?:Ω|Ω|[Oo]hm)", "megaohm"), ("MA", "megaampere"), ("MW", "megawatt")):
        text = re.sub(r"(?<![a-zA-Z])" + pattern + r"\b", unit, text)
    text = fold(text).replace("μ", "u").strip(" .?!")
    text = re.sub(
        r"\b(dieci|undici|dodici|tredici|quattordici|quindici|sedici|diciassette|diciotto|diciannove|venti|ventiquattro|venticinque|cento|twelve|douze|zwolf)\b",
        lambda m: str(
            dict(
                dieci=10,
                undici=11,
                dodici=12,
                tredici=13,
                quattordici=14,
                quindici=15,
                sedici=16,
                diciassette=17,
                diciotto=18,
                diciannove=19,
                venti=20,
                ventiquattro=24,
                venticinque=25,
                cento=100,
                twelve=12,
                douze=12,
                zwolf=12,
            )[m[0]]
        ),
        text,
    )
    text = re.sub(r"(?<=\d) volte\b", " volt", text)
    for line in aliases.splitlines():
        key, _, value = line.partition("=")
        if key.strip() and value.strip():
            text = text.replace(fold(key.strip()), fold(value.strip()))[:4096]
    for words in DIGITS:
        text = re.sub(
            r"\b(" + words.replace(" ", "|") + r")\b", lambda m: str(words.split().index(m[1])), text
        )
    text = re.sub(r"\b(\d+)\s*k\s*(\d+)\b", r"\1.\2 kohm", text)
    text = re.sub(r"\ba\s+(?=\d+\s*(volt|v|watt|mm)\b)", "", text)
    text = re.sub(r"\b([a-z])\s+(\d+)\b", r"\1\2", text)
    text = re.sub(r"\b(" + "|".join(WORDS) + r")\b", lambda m: WORDS[m[1]], text)
    text = re.sub(r"\b(almeno|at least|mindestens|au moins)\s*", ">=", text)
    return re.sub(r"\b(al massimo|at most|hochstens|au plus)\s*", "<=", text)


def measurements(text):
    for match in NUM.finditer(text):
        op, value, unit = match.groups()
        family, ratio = UNITS[unit]
        yield family, op or "=", float(value.replace(",", ".")) * ratio


def fields(text):
    data = {}
    for line in clean(text, 4000, True).splitlines():
        if line.strip():
            key, sep, val = line.partition("=")
            if not sep or fold(key.strip()) in data:
                fail()
            data[fold(clean(key, 60))] = clean(val, 100)
    return data


def hints(item):
    units = {}
    definitions = records("fields")
    for cat in item["categories"]:
        for key, unit in definitions.get(str(cat["id"]), {}).items():
            units.setdefault(key, set()).add(unit)
    return {key: sorted(options) for key, options in units.items()}


def attributes(code, text):
    item = article(code, True)
    values = fields(text)
    for key, options in hints(item).items():
        if key in values and re.fullmatch(r"-?\d+(?:[.,]\d+)?", values[key]):
            if len(options) != 1:
                fail()  # Require explicit units for conflicting category definitions.
            values[key] += " " + options[0]
    put("spec", item["barcode"], values, item["barcode"])


def matches_field(value, op, expected):
    a, b = normalize(value), normalize(expected)
    if op not in OPS:
        fail()
    x, y = list(measurements(a)), list(measurements(b))
    if x and y:
        return x[0][0] == y[0][0] and OPS[op](x[0][2], y[0][2])
    if all(re.fullmatch(r"-?\d+(?:[.,]\d+)?", s) for s in (a, b)):
        return OPS[op](float(a.replace(",", ".")), float(b.replace(",", ".")))
    return op == "=" and a == b


def similarity(query, candidates):
    if not candidates:
        return []
    if os.getenv("SO_EMBED_URL"):
        vectors = []
        inputs = [query] + [row["text"][:1500] for row in candidates]
        for offset in range(0, len(inputs), 48):
            chunk = inputs[offset : offset + 48]
            data = remote(
                "EMBED", json=dict(model=os.getenv("SO_EMBED_MODEL") or "default", input=chunk)
            )
            batch = sorted(data.get("data", []), key=lambda d: d["index"])
            if [x["index"] for x in batch] != list(range(len(chunk))):
                fail()
            for item in batch:
                v = item["embedding"]
                length = math.hypot(*v)
                if not length or not math.isfinite(length) or (vectors and len(v) != len(vectors[0])):
                    fail()
                vectors.append([n / length for n in v])
        scores = [sum(a * b for a, b in zip(vectors[0], x)) for x in vectors[1:]]
    else:

        def concepts(text):
            words = set(re.findall(r"\w+", fold(text))) - STOP
            return words | {
                str(i) + "@" for i, line in enumerate(CONCEPTS) if words.intersection(line.split())
            }

        keys = concepts(query)
        scores = [len(keys & concepts(row["text"])) / max(len(keys), 1) for row in candidates]
    for row, score in zip(candidates, scores):
        row["score"] = score
    return sorted((r for r in candidates if r["score"] > 0), key=lambda r: -r["score"])


def search(form, enabled):
    query = clean(form.get("q"), 320, True)
    text = normalize(query, read("settings", "aliases", ""))
    semantic = form.get("semantic") == "1" and "semantic" in enabled
    tech = bool({"voice", "spec"} & set(enabled))
    field = fold(clean(form.get("field"), 60, True)) if "spec" in enabled else ""
    target = clean(form.get("value"), 100, True)
    category = clean(form.get("category"), 256, True)
    tests = list(measurements(text)) if tech else []
    place = form.get("location", "")
    options = locations.options()
    if place and not any(l["uid"] == place for l in options):
        fail()
    terms = re.findall(r"[\w.-]+", NUM.sub(" ", text) if tech else text)
    words = [t for t in terms if t not in STOP and t.strip(".-")]
    matches = []
    draft = {}
    command = re.fullmatch(
        r"(sposta|trasferisci|move|deplace|verschiebe|scarica|preleva|issue|retire|entnehme)\s+(\d{1,6})\s+(.+)",
        text,
    )
    if command and "voice" in enabled and int(command[2]) > 0:
        moving = command[1] in ("sposta", "trasferisci", "move", "deplace", "verschiebe")
        product, *destination = (
            re.split(r"\s+(?:al|alla|in|a|to|vers|nach)\s+", command[3], maxsplit=1)
            if moving
            else [command[3]]
        )
        dest = [
            p for p in options if destination and destination[0] in normalize(p["label"]).split(" / ")
        ]
        draft = dict(
            kind="transfer" if moving else "dispatch",
            qty=int(command[2]),
            destination=dest[0]["uid"] if len(dest) == 1 else "",
        )
        words = [
            w
            for w in re.findall(r"[\w.-]+", NUM.sub(" ", product))
            if w not in STOP and w not in ("pezzi", "pz", "unita")
        ]
    if not place and not draft:
        for loc in options:
            name = normalize(loc["label"]).split(" / ")
            if any(part and re.search(r"(?<!\w)" + re.escape(part) + r"(?!\w)", text) for part in name):
                matches.append(loc)
        if len(matches) == 1:
            place = matches[0]["uid"]
        elif matches:
            exact = [l for l in matches if all(normalize(p) in text for p in l["label"].split(" / "))]
            if len(exact) == 1:
                place = exact[0]["uid"]
            elif len({l["label"].split(" / ")[0] for l in matches}) > 1:
                return dict(ambiguous=matches, results=[], missing=[], query=query, filters=[], place="")
    places = [l for l in options if l["uid"] == place] if place else matches
    if places:
        words = [w for w in words if not any(w in normalize(p["label"]).split() for p in places)]
    scope = {l["uid"] for l in places}
    context = form.get("context", "") if not words and not tests else ""
    serial = re.search(r"\b(?:seriale|serial|seriennummer|numero de serie)\s+(.+)", text)
    serial_query = ""
    if serial:
        serial_query = "".join(
            {"esse": "s", "emme": "m", "erre": "r", "acca": "h", "effe": "f"}.get(w, w)
            for w in serial[1].split()
        )
        words = []
    # Resolve a serial outside stock without attributing it to a shelf or speaking its assignee.
    assigned = {}
    if serial_query:
        semantic = False
        draft = {}
        if not scope and not form.get("available"):
            for name in ("use", "loans"):
                if name in enabled:
                    for assignment in records(name + "_active").values():
                        if serial_query in (fold(s) for s in assignment["serials"]):
                            assigned[assignment["code"]] = dict(kind=name, owner=assignment["owner"])
    attrs = records("spec") if tech or semantic else {}
    used = records("use_active")
    using = Counter()
    for entry in used.values():
        using[entry["code"]] += entry["qty"]
    items = db.list_articles()
    candidates = []
    missing = []
    for item in items:
        code = item["barcode"]
        if context and code != context:
            continue
        paths = [c["path"] for c in item["categories"]]
        if category and not any(p == category or p.startswith(category + " / ") for p in paths):
            continue
        data = attrs.get(code, {})
        label = " ".join(
            str(item.get(k) or "")
            for k in (
                "name",
                "brand",
                "description",
                "barcode",
                "product_code",
                "pn_barcode",
                "item_barcode",
            )
        )
        label += " " + " ".join(paths) + " " + " ".join(f"{k} {v}" for k, v in data.items())
        value = normalize(label)
        if not semantic and not all(
            (w in value or (w.endswith(("i", "e")) and len(w) > 4 and w[:-1] in value)) for w in words
        ):
            continue
        lots = Counter()
        for b in item["batches"]:
            if b["quantity"] <= 0 or (scope and b["location_id"] not in scope):
                continue
            if serial_query and serial_query not in [
                fold(s) for s in stock_codes.lines(b["serial_numbers"])
            ]:
                continue
            lots[b["location_id"] or b["location"]] += b["quantity"]
        if (scope or serial_query or form.get("available")) and not lots and code not in assigned:
            continue
        available = list(measurements(value))
        if (field and field not in data) or any(
            not any(u == unit for u, _, _ in available) for unit, _, _ in tests
        ):
            missing.append(item)
            continue
        if field and not matches_field(data[field], form.get("operator", "="), target):
            continue
        if not all(any(u == unit and OPS[op](v, n) for u, _, v in available) for unit, op, n in tests):
            continue
        labels = {l["uid"]: l["label"] for l in options}
        candidates.append(
            dict(
                code=code,
                name=item["name"],
                category=paths[0] if paths else "",
                text=label,
                attributes=data,
                total=item["quantity"],
                used=using[code],
                assignment=assigned.get(code),
                qty=item["quantity"] if code in assigned else sum(lots.values()),
                places=[
                    dict(
                        uid=k if k in labels else "",
                        label=labels.get(k, k or tr("Nessuna ubicazione")),
                        qty=n,
                    )
                    for k, n in lots.most_common()
                ],
            )
        )
    results = similarity(query, candidates) if semantic and query else candidates
    if semantic and query and not os.getenv("SO_EMBED_URL"):
        for r in results:
            r["score"] = round(r["score"], 2)
    return dict(
        results=results,
        missing=missing,
        query=query,
        place=place,
        draft=draft,
        filters=words
        + [m[0].strip() for m in NUM.finditer(text)]
        + ([tr("Seriale") + " " + serial_query.upper()] if serial_query else []),
    )
