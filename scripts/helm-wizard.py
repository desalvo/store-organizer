#!/usr/bin/env python3
"""Offline Helm setup. Only --check and --apply contact the selected cluster."""
import argparse
import base64
import binascii
import json
import os
import re
import secrets
import subprocess
import sys
import tarfile
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

try:
    import yaml
except ImportError:
    sys.exit("Installa PyYAML con python3 -m pip install PyYAML==6.0.3")

CHART = Path(__file__).resolve().parents[1] / "charts" / "store-organizer"
NAME = "store-organizer"
CLAIMS = {"data": "-data", "uploads": "-uploads", "postgres": "-postgres-data"}
DNS = r"[a-z0-9](?:[-a-z0-9]{0,61}[a-z0-9])?"
RELEASE = r"[a-z](?:[-a-z0-9]{0,43}[a-z0-9])?"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def command(*args, stdin=None):
    result = subprocess.run(args, text=True, input=stdin, capture_output=True, check=False)
    if result.returncode:
        # Never echo Kubernetes responses or a rejected Secret.
        detail = result.stderr[:650] if args[0] == "helm" and args[1] in ("lint", "template") else ""
        raise ValueError(f"{args[0]} {args[1]} fallito. Controlla parametri, risorse e permessi. {detail}")
    return result.stdout


def source_ingress(path):
    """Read only ingress.yaml. No extraction, shell, Secret or ConfigMap import."""
    if path.is_dir():
        file = path / "ingress.yaml"
        require(not file.is_symlink() and file.is_file(), "Ingress non valido")
        with file.open("rb") as stream:
            raw = stream.read(65537)
    else:
        with tarfile.open(path, "r:*") as archive:
            members = [i for i in archive if PurePosixPath(i.name).name == "ingress.yaml"]
            require(len(members) == 1, "Serve un solo ingress.yaml")
            member = members[0]
            filename = PurePosixPath(member.name)
            require(member.isfile() and not filename.is_absolute() and ".." not in filename.parts
                    and member.size <= 65536, "Percorso o formato Ingress non ammesso")
            raw = archive.extractfile(member).read(65537)
    require(len(raw) <= 65536, "Ingress troppo grande")
    doc = yaml.safe_load(raw)
    spec, meta = doc["spec"], doc["metadata"]
    name, ns = meta["name"], meta["namespace"]
    ann = meta.get("annotations", {})
    require(doc["kind"] == "Ingress" and len(spec["rules"]) == len(spec["tls"]) == 1,
            "Serve un Ingress TLS con un solo host")
    rule, tls = spec["rules"][0], spec["tls"][0]
    paths = rule["http"]["paths"]
    svc = paths[0]["backend"]["service"]
    require(len(paths) == 1 and paths[0]["path"] == "/" and svc["name"] == name
            and svc["port"]["number"] == 80 and tls["hosts"] == [rule["host"]],
            "Controlla host TLS, servizio e percorso /")
    cls = spec.get("ingressClassName") or ann.get("kubernetes.io/ingress.class")
    require(cls and ann.get("kubernetes.io/ingress.class", cls) == cls, "Classi Ingress incoerenti")
    return ns, name, dict(enabled=True, host=rule["host"], className=cls,
                          legacyClassAnnotation="kubernetes.io/ingress.class" in ann,
                          tlsSecretName=tls.get("secretName") or "",
                          timeoutServer=ann.get("haproxy-ingress.github.io/timeout-server", ""))


def validate(plan):
    require(set(plan) == {"namespace", "release", "migration"} and type(plan["migration"]) is bool,
            "Piano non valido")
    require(re.fullmatch(DNS, plan["namespace"]) and re.fullmatch(RELEASE, plan["release"]),
            "Nome namespace o release non valido")


def render(plan, values):
    validate(plan)
    command("helm", "lint", "--strict", str(CHART), "-f", "-", stdin=values)
    return command("helm", "template", plan["release"], str(CHART), "-n", plan["namespace"],
                   "-f", "-", stdin=values)


def prepare(args):
    def ask(title, default):
        if args.batch:
            return default
        answer = input(f"{title} [{default}] ").strip()
        return (answer or default) if answer != "-" else ""

    def yes(title, default):
        choice = ask(title + " (s/n)", "s" if default else "n").lower()
        require(choice in ("s", "si", "sì", "y", "n", "no"), "Rispondi s oppure n")
        return choice not in ("n", "no")

    values = yaml.safe_load((CHART / "values.yaml").read_text())
    migration = bool(args.source)
    print("Store Organizer · Helm   |   1/4  Installazione")
    print("Invio accetta il valore proposto. Il segno - svuota un campo facoltativo.")
    if migration:
        ns, name, ingress = source_ingress(args.source)
        values["ingress"].update(ingress)
        print(f"Migrazione {ns}/{name}. Riuso dei tre PVC e del Secret esistenti.")
        for key, suffix in CLAIMS.items():
            values["storage"][key]["existingClaim"] = name + suffix
    else:
        ns = ask("Namespace", args.namespace)
        name = ask("Release", args.release)
    plan = dict(namespace=ns, release=name, migration=migration)
    validate(plan)
    print("2/4  Immagine, PostgreSQL 18 e volumi")
    values["image"] = ask("Immagine applicativa", values["image"])
    require(not (migration and args.backup_claim), "Aggiungi il volume backup dopo la migrazione")
    if not migration:
        values["backupExistingClaim"] = ask("PVC separato per i backup (facoltativo)", args.backup_claim)
        for key in CLAIMS:
            v = values["storage"][key]
            v["size"] = ask("Dimensione " + key, v["size"])
    print("3/4  Riconoscimento etichette")
    print("OCR e codici sempre locali. Qwen3-VL richiede un nodo Linux amd64, 1 CPU e 3 GiB liberi.")
    require(not (args.vision_mode and args.vision is False), "Scegli una modalità oppure --no-vision")
    enabled = bool(args.vision_mode) or (args.vision if args.vision is not None else yes("Abilitare la visione AI?", False))
    vision = values["vision"]
    vision["enabled"] = enabled
    if enabled:
        mode = args.vision_mode or ask("Modalità AI (embedded nel server, service separato, external remoto)", "embedded")
        require(mode in ("embedded", "service", "external"), "Modalità AI non valida")
        vision["mode"] = mode
        if mode == "external":
            vision["existingSecret"] = ask("Secret con SO_LABEL_VISION_* oppure vuoto per configurare il provider dalla GUI", "")
            print("Imposta il provider e prova la lettura in Amministrazione → Intelligenza artificiale.")
    weights = enabled and vision["mode"] != "external"
    if not migration or weights:
        values["storage"]["className"] = ask("StorageClass per nuovi PVC, vuoto per default", args.storage_class)
    if weights:
        values["vision"]["storage"]["size"] = ask("Volume dei pesi", "4Gi")
    print("4/4  HTTPS e certificato")
    ing = values["ingress"]
    if not migration:
        ing["enabled"] = yes("Creare Ingress HTTPS?", bool(args.host) or not args.batch)
        if ing["enabled"]:
            ing["host"] = ask("Host DNS senza https://", args.host)
            ing["className"] = ask("Classe Ingress", "haproxy")
    if ing["enabled"]:
        require(re.fullmatch(DNS + r"(?:\." + DNS + ")*", ing["host"]), "Nome host non valido")
        require(re.fullmatch(DNS, ing["className"]), "Classe non valida")
        print("Host", ing["host"], "· classe", ing["className"])
        if migration:
            require(re.fullmatch(r"[a-z0-9.-]*", ing["tlsSecretName"]), "Secret TLS non valido")
            require(re.fullmatch(r"(?:[1-9][0-9]*[sm])?", ing["timeoutServer"]), "Timeout non valido")
        else:
            ing["tlsSecretName"] = ask("Secret TLS, vuoto per il certificato del controller", ing["tlsSecretName"])
        if ing["className"] == "haproxy":
            timeout = ing["timeoutServer"] or "200s"
            if enabled and not migration and timeout == "200s":
                timeout = "300s"
            ing["timeoutServer"] = ask("Timeout HAProxy", timeout)
        print("TLS", ing["tlsSecretName"] or "predefinito del controller")
    data = yaml.safe_dump(values, sort_keys=False)
    manifest = render(plan, data)
    directory = args.output
    require(not directory.exists(), "Destinazione esistente. Specifica una nuova cartella con --output")
    directory.mkdir(mode=0o700, parents=True)
    for filename, body in (("plan.json", json.dumps(plan, indent=2) + "\n"),
                           ("values.yaml", data), ("rendered.yaml", manifest)):
        (directory / filename).write_text(body)
    print(f"Piano locale in {directory}. Profilo AI {vision['mode'] if enabled else 'spento'}. Nessun accesso al cluster.")
    print("Controlla rendered.yaml. Usa --check", directory, "prima di --apply", directory)


def check_existing(live, expected, ns, name):
    """Allow only compatible, unmanaged resources from the classic installation."""
    kind = live["kind"]
    meta = live["metadata"]
    annotations = meta.get("annotations", {})
    labels = meta.get("labels", {})
    require(not meta.get("ownerReferences") and not meta.get("deletionTimestamp")
            and labels.get("app.kubernetes.io/managed-by") in (None, "Helm")
            and annotations.get("meta.helm.sh/release-name", name) == name
            and annotations.get("meta.helm.sh/release-namespace", ns) == ns,
            "Risorsa gestita da un altro proprietario o in eliminazione")
    current, wanted = live["spec"], expected["spec"]
    if kind == "Ingress":
        require(current["rules"] == wanted["rules"] and
                current.get("ingressClassName") == wanted["ingressClassName"]
                and current.get("tls") == wanted["tls"], "Host, percorso, classe o TLS diversi dall’Ingress attivo")
        return
    require(current["selector"] == wanted["selector"], "Selettori incompatibili")
    if kind == "Service":
        require(current["type"] == "ClusterIP" and len(current["ports"]) == 1
                and all(current["ports"][0][k] == wanted["ports"][0][k] for k in ("port", "targetPort")),
                "Il Service esistente è diverso")
        return

    def mounts(spec):
        return {v["name"]: v["persistentVolumeClaim"]["claimName"]
                for v in spec["volumes"] if "persistentVolumeClaim" in v}

    pod = current["template"]["spec"]
    dest = wanted["template"]["spec"]
    require(mounts(pod) == mounts(dest) and len(pod["containers"]) == 1 and current["replicas"] == 1,
            "PVC, numero di container o repliche diversi")
    container = pod["containers"][0]
    target = dest["containers"][0]
    require(container["name"] == target["name"], "Container inatteso")
    if container["name"] == "postgres":
        env = {e["name"]: e for e in container["env"]}
        for var in target["env"]:
            found = env[var["name"]]
            if "value" in var:
                require(found["value"] == var["value"], "Configurazione PostgreSQL diversa")
            else:
                ref = found["valueFrom"]["secretKeyRef"]
                require(all(ref[k] == var["valueFrom"]["secretKeyRef"][k] for k in ("name", "key")),
                        "Secret PostgreSQL diverso")
        require(container["image"] == target["image"] and
                container["volumeMounts"] == target["volumeMounts"], "Controlla versione e mount PostgreSQL")
    else:
        require(any(ref.get("secretRef", {}).get("name") == target["envFrom"][1]["secretRef"]["name"]
                    for ref in container["envFrom"]), "Secret dello store diverso")
        require(not container.get("env"), "Personalizzazioni env da verificare prima della migrazione")


def check_database(config, password, name):
    """Stop before a legacy DSN would select a different database or user."""
    require(config.get("SO_DATABASE_BACKEND") in ("postgresql", "postgres"),
            "La migrazione richiede PostgreSQL")
    url = config.get("SO_DATABASE_URL") or config.get("SO_POSTGRES_URL")
    host = name + "-postgres"
    if url:
        try:
            dsn = urlsplit(url)
            ok = (dsn.scheme in ("postgresql+psycopg", "postgresql", "postgres")
                  and dsn.hostname == host and dsn.port in (None, 5432)
                  and dsn.path == "/store_organizer" and dsn.username == "store_organizer"
                  and not dsn.query and not dsn.fragment
                  and unquote(dsn.password or "").encode() == base64.b64decode(password, validate=True))
        except (ValueError, binascii.Error):
            ok = False
        require(ok, "URL PostgreSQL e Secret incompatibili. Verifica le credenziali senza stamparle")
        print("Dopo la verifica del passaggio, ritira la vecchia ConfigMap con URL e ruota la password.")
    else:
        require(config.get("POSTGRES_HOST") == host, "Host PostgreSQL inatteso")


def execute(directory, apply):
    plan = json.loads((directory / "plan.json").read_text())
    raw = (directory / "values.yaml").read_text()
    manifest = render(plan, raw)
    require(manifest == (directory / "rendered.yaml").read_text(),
            "Piano modificato o chart aggiornata. Genera e controlla un nuovo piano")
    cfg = yaml.safe_load(raw)
    name, ns = plan["release"], plan["namespace"]
    ctx = command("kubectl", "config", "current-context").strip()
    require(ctx, "Seleziona un contesto Kubernetes")
    print(f"Contesto {ctx} · namespace {ns} · release {name} · {cfg['image']}")
    kube = ["kubectl", "--context", ctx, "-n", ns]
    helm = ["--kube-context", ctx, "-n", ns]

    def read(kind, object_name):
        doc = command(*kube, "get", kind, object_name, "--ignore-not-found", "-o", "json")
        return json.loads(doc) if doc.strip() else None

    migrate = plan["migration"]
    exists = bool(read("namespace", ns))
    require(exists or not migrate, "Il namespace da migrare non esiste")
    helm4 = command("helm", "version", "--short").startswith("v4.")
    states = [] if helm4 else ["--all"]
    releases = json.loads(command("helm", "list", *helm, *states, "--filter", "^" + name + "$", "-o", "json"))
    require(len(releases) <= 1, "Release ambigua")
    upgrade = bool(releases)
    if upgrade:
        release = releases[0]
        require(release["chart"].startswith("store-organizer-") and release["status"] == "deployed",
                "Release estranea o non pronta. Controlla helm status")
        old = json.loads(command("helm", "get", "values", name, *helm, "--all", "-o", "json"))
        require(all(old["storage"][k]["existingClaim"] == cfg["storage"][k]["existingClaim"]
                    for k in CLAIMS) and old["existingSecret"] == cfg["existingSecret"],
                "Cambio PVC o Secret bloccato")
        require(not old.get("backupExistingClaim") or old["backupExistingClaim"] == cfg.get("backupExistingClaim"),
                "Mantieni il PVC di backup già configurato")
    if cfg.get("backupExistingClaim"):
        claim = cfg["backupExistingClaim"]
        require(claim not in [cfg["storage"][k]["existingClaim"] or name + CLAIMS[k] for k in CLAIMS],
                "Usa un PVC di backup dedicato")
        current = read("pvc",claim)
        require(current and current.get("status",{}).get("phase")=="Bound"
                and not current["metadata"].get("deletionTimestamp"), "PVC backup non pronto")
    if migrate:
        for key, suffix in CLAIMS.items():
            claim = cfg["storage"][key]["existingClaim"]
            require(claim == name + suffix, "Nome PVC inatteso")
            current = read("pvc", claim)
            require(current and current.get("status", {}).get("phase") == "Bound"
                    and not current["metadata"].get("deletionTimestamp"), "PVC non pronto " + claim)
    ing = cfg["ingress"]
    if ing["enabled"] and ing["tlsSecretName"]:
        tls = read("secret", ing["tlsSecretName"])
        require(tls and tls.get("type") == "kubernetes.io/tls", "Secret TLS assente o non valido")
    adoption = []
    config_name = None
    eligible = {("Deployment", name), ("Deployment", name + "-postgres"),
                ("Service", name), ("Service", name + "-postgres"), ("Ingress", name)}
    for obj in yaml.safe_load_all(manifest):
        if not obj:
            continue
        kind, res = obj["kind"], obj["metadata"]["name"]
        current = read(kind, res) if exists else None
        if migrate and not upgrade and (kind, res) in eligible:
            require(current, f"Manca {kind}/{res}")
            check_existing(current, obj, ns, name)
            if (kind, res) == ("Deployment", name):
                sources = current["spec"]["template"]["spec"]["containers"][0]["envFrom"]
                refs = [item["configMapRef"]["name"] for item in sources if "configMapRef" in item]
                require(len(refs) == 1, "Controlla la ConfigMap dello store")
                config_name = refs[0]
            adoption.append((kind, res, current["metadata"]["resourceVersion"]))
        elif current:
            ann = current["metadata"].get("annotations", {})
            require(upgrade and ann.get("meta.helm.sh/release-name") == name
                    and ann.get("meta.helm.sh/release-namespace") == ns, f"Conflitto {kind}/{res}")
    if migrate and not upgrade:
        require(len(adoption) == 5, "Piano di migrazione incompleto")
    pending = []
    app_secret = cfg["existingSecret"] or name + "-secret"
    token_secret = cfg["vision"]["existingSecret"] or name + "-vision-auth"
    vision = cfg["vision"]
    external = vision.get("mode") == "external"
    if vision["enabled"] and external and vision["existingSecret"]:
        obj = read("secret", vision["existingSecret"]) if exists else None
        require(obj and all(obj.get("data", {}).get(k) for k in ("SO_LABEL_VISION_URL", "SO_LABEL_VISION_MODEL")),
                "Secret del provider esterno non trovato o incompleto")
    for secret, keys, generate in (
        (app_secret, ("SECRET_KEY", "POSTGRES_PASSWORD", "ADMIN_USERNAME", "ADMIN_INITIAL_PASSWORD"),
         not migrate and not upgrade and not cfg["existingSecret"]),
        (token_secret, ("token",), not cfg["vision"]["existingSecret"]),
    ):
        if keys == ("token",) and (not vision["enabled"] or vision.get("mode", "service") != "service"):
            continue
        obj = read("secret", secret) if exists else None
        if obj:
            data = obj.get("data", {})
            require(all(data.get(key) for key in keys), f"Chiavi mancanti nel Secret {secret}")
            if config_name and secret == app_secret:
                config = read("configmap", config_name)
                require(config, "ConfigMap mancante")
                check_database(config["data"], data["POSTGRES_PASSWORD"], name)
            require(not ({"SO_DATABASE_URL", "SO_POSTGRES_URL", "POSTGRES_HOST", "SO_LABEL_VISION_URL",
                          "SO_LABEL_VISION_MODEL", "SO_LABEL_VISION_API_KEY"} & data.keys()),
                    "Controlla le impostazioni del database nel Secret")
        else:
            require(generate, "Secret non trovato " + secret)
            pending.append((secret, keys))

    print("Aggiornamento" if upgrade else "Migrazione" if migrate else "Nuova installazione")
    for kind, res, _ in adoption:
        print("Passaggio a Helm", kind, res)
    for secret, _ in pending:
        print("Nuovo Secret", secret)
    print("Ingress", ing["host"] or "disabilitato", "· AI", vision.get("mode", "service") if vision["enabled"] else "spenta")
    if not apply:
        print("Controlli preliminari superati. Nessuna modifica.")
        return
    if adoption:
        print("Verifica backup di PostgreSQL, PVC e Secret. Sospendi il precedente gestore e prevedi un riavvio.")
    confirmation = ("MIGRA " if adoption else "APPLICA ") + ctx + "/" + ns + "/" + name
    require(input("Per procedere digita " + confirmation + "\n> ") == confirmation, "Operazione annullata")
    if not exists:
        command(*kube, "create", "namespace", ns)
    for secret, keys in pending:
        data = {k: "admin" if k == "ADMIN_USERNAME" else secrets.token_hex(32) for k in keys}
        doc = {"apiVersion": "v1", "kind": "Secret", "type": "Opaque",
               "metadata": {"name": secret, "namespace": ns}, "stringData": data}
        command(*kube, "create", "-f", "-", stdin=json.dumps(doc))
    for kind, res, version in adoption:
        # Optimistic concurrency. Only five checked, named existing resources can be adopted.
        patch = {"metadata": {"resourceVersion": version,
                 "annotations": {"meta.helm.sh/release-name": name, "meta.helm.sh/release-namespace": ns},
                 "labels": {"app.kubernetes.io/managed-by": "Helm"}}}
        command(*kube, "patch", kind, res, "--type=merge", "-p", json.dumps(patch))
    method = "upgrade" if upgrade else "install"
    args = ["helm", method, name, str(CHART), *helm, "-f", "-", "--wait", "--timeout", "25m"]
    if helm4:
        args.append("--server-side=false")
    print("Attendo Helm. Il primo download dei pesi può richiedere diversi minuti.", flush=True)
    subprocess.run(args, input=raw, text=True, check=True)
    print("Completato. Controlla /ready, login e giacenze prima di riaprire lo store.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", type=Path, help="verifica il piano sul cluster in sola lettura")
    mode.add_argument("--apply", type=Path, help="verifica il piano e chiede conferma prima delle modifiche")
    mode.add_argument("--from-archive", dest="source", type=Path, help="migrazione da cartella o tar.gz Kustomize")
    parser.add_argument("--output", type=Path, default=Path("store-plan"))
    parser.add_argument("--namespace", default=NAME)
    parser.add_argument("--release", default=NAME)
    parser.add_argument("--host", default="")
    parser.add_argument("--storage-class", default="")
    parser.add_argument("--backup-claim", default="", help="PVC già esistente dedicato ai backup")
    parser.add_argument("--vision-mode", choices=("embedded", "service", "external"), help="abilita AI con il profilo scelto")
    parser.add_argument("--vision", action=argparse.BooleanOptionalAction, default=None)
    parser.add_argument("--batch", action="store_true", help="prepara il piano senza domande")
    args = parser.parse_args()
    os.umask(0o077)
    if args.check or args.apply:
        require(not args.batch and args.vision is None and not args.vision_mode and not args.backup_claim, "Usa solo --check o --apply e la cartella del piano")
        execute(args.check or args.apply, bool(args.apply))
    else:
        prepare(args)


if __name__ == "__main__":
    try:
        main()
    except (UnicodeError, json.JSONDecodeError):
        sys.exit("Dati non validi nel piano o nella risposta del cluster")
    except (ValueError, FileNotFoundError) as error:
        sys.exit(str(error))
    except (OSError, EOFError, KeyError, TypeError, IndexError, AttributeError, yaml.YAMLError,
            tarfile.TarError, subprocess.CalledProcessError, KeyboardInterrupt):
        sys.exit("Operazione interrotta. Verifica file, dipendenze e stato della release prima di riprovare.")
