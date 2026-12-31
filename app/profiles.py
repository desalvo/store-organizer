"""Editable manufacturer details shared by the register and the InvenTree adapter."""
import json
from urllib.parse import urlsplit

from .database import execute

FIELDS = {
    "description": "Descrizione", "contact": "Referente", "phone": "Telefono",
    "email": "Email", "address": "Indirizzo", "tax_id": "Identificativo fiscale",
    "currency": "Valuta", "tags": "Tag", "roles": "Ruoli", "status": "Stato",
    "parameters": "Parametri", "notes": "Note", "source_id": "ID azienda InvenTree",
    "parts_manufactured": "Parti prodotte in InvenTree", "parts_supplied": "Parti fornite in InvenTree",
}


def web_link(value):
    value = (value or "").strip()
    try:
        url = urlsplit(value)
        if url.scheme in ("https","http") and url.hostname and url.username is None and "\\" not in value:
            return value
    except ValueError:
        pass
    return ""


def read(row):
    return json.loads(row.get("profile_data") or "{}")


def save(name, existing, values, *, fill=False):
    data = read(existing)
    for k in FIELDS:
        if k in values and not (fill and data.get(k)):
            data[k] = values[k].strip()
    execute("UPDATE brands SET profile_data=:profile WHERE name=:name",
            dict(profile=json.dumps(data, ensure_ascii=False), name=name))
