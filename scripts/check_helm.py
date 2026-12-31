"""Offline release checks. No credentials, kubectl or cluster required."""
import base64
import copy
import io
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tarfile
import tempfile

import yaml


ROOT = Path(__file__).resolve().parents[1]
CHART = ROOT / "charts/store-organizer"
WIZ = ROOT / "scripts/helm-wizard.py"
api = runpy.run_path(str(WIZ))
NAME = "store-organizer"
HOST = "stock.example.org"
NS = "stock-test"


def run(*args, ok=True, stdin=None):
    cmd = subprocess.run(args, text=True, input=stdin, capture_output=True)
    assert (cmd.returncode == 0) == ok, (args, cmd.stderr[:500])
    return cmd.stdout


def rejects(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError("Expected configuration to be refused")


def index(raw):
    items = [obj for obj in yaml.safe_load_all(raw) if obj]
    assert all(obj["metadata"]["namespace"] == NS for obj in items)
    assert not any(obj["kind"] == "Secret" for obj in items)
    docs = {(obj["kind"], obj["metadata"]["name"]): obj for obj in items}
    assert len(items) == len(docs)
    return docs


def chart(**sets):
    args = ["helm", "template", NAME, CHART, "-n", NS]
    for key, value in sets.items():
        args.extend(("--set", f"{key}={value}"))
    return run(*args)


def verify():
    print(run("helm", "version", "--short").strip())
    run("helm", "lint", CHART, "--strict")
    assert (CHART / "weights.py").read_bytes() == (ROOT / "k8s/vision/weights.py").read_bytes()
    base = chart()
    assert "SO_LABEL_VISION_" not in base and "SO_POSTGRES_URL" not in base
    assert "networking.k8s.io" not in base and "kind: Secret" not in base
    assert len(index(base)) == 8
    separate = index(chart(backupExistingClaim="archive-existing"))
    app = separate["Deployment",NAME]["spec"]["template"]["spec"]
    assert any(v.get("persistentVolumeClaim",{}).get("claimName")=="archive-existing" for v in app["volumes"])
    assert separate["ConfigMap",NAME+"-runtime"]["data"]["SO_BACKUP_DIR"]=="/app/backups"
    for invalid in ("ingress.enabled=true", "ingress.host=https://invalid", "postgres.password=bad",
                    "vision.enabled=perhaps", "vision.mode=bogus", "storage.data.size=zero",
                    "storage.data.existingClaim=store-organizer-uploads"):
        run("helm", "template", NAME, CHART, "--set", invalid, ok=False)
    options = {"ingress.host": HOST, "ingress.enabled": "true"}
    ingress = index(chart(**options))["Ingress", NAME]
    tls = ingress["spec"]["tls"]
    assert tls == [{"hosts": [HOST]}]
    expected = {"kubernetes.io/ingress.class": "haproxy",
                "haproxy-ingress.github.io/ssl-redirect": "true",
                "haproxy-ingress.github.io/timeout-server": "200s"}
    assert ingress["metadata"]["annotations"] == expected
    assert ingress["spec"]["rules"][0]["http"]["paths"][0]["backend"]["service"]["port"]["number"] == 80
    custom = index(chart(**options, **{"ingress.className": "custom", "ingress.tlsSecretName": "own",
                                       "ingress.legacyClassAnnotation": "false"}))["Ingress", NAME]
    assert custom["spec"]["tls"][0]["secretName"] == "own"
    assert "annotations" not in custom["metadata"]
    embed = {"vision.enabled": "true", "vision.mode": "embedded"}
    local = index(chart(**options, **embed))
    assert len(local) == 10 and ("Service", NAME + "-vision") not in local
    pod = local["Deployment", NAME]["spec"]["template"]["spec"]
    container = pod["containers"][0]
    assert {e["name"]: e["value"] for e in container["env"]} == {
        "SO_VISION_MODE": "embedded", "SO_VISION_MODELS_DIR": "/app/vision"}
    assert {"name": "vision-models", "mountPath": "/app/vision"} in container["volumeMounts"]
    assert local["PersistentVolumeClaim", NAME + "-vision-models"]["spec"]["resources"]["requests"]["storage"] == "4Gi"
    reused = index(chart(**embed, **{"vision.storage.existingClaim": "already-there"}))
    assert len(reused) == 8 and "already-there" in str(reused["Deployment", NAME])
    remote = index(chart(**{"vision.enabled": "true", "vision.mode": "external",
                            "vision.existingSecret": "remote-api"}))
    assert len(remote) == 8 and ("Deployment", NAME + "-vision") not in remote
    remote_env = remote["Deployment", NAME]["spec"]["template"]["spec"]["containers"][0]["env"]
    assert all(e["valueFrom"]["secretKeyRef"]["name"] == "remote-api" for e in remote_env)
    assert [e["valueFrom"]["secretKeyRef"]["optional"] for e in remote_env] == [False, False, True]
    full = index(chart(**options, **{"vision.enabled": "true"}))
    assert len(full) == 14
    assert full["Ingress", NAME]["metadata"]["annotations"]["haproxy-ingress.github.io/timeout-server"] == "300s"
    assert full["Service", NAME + "-vision"]["spec"]["type"] == "ClusterIP"
    assert full["NetworkPolicy", NAME + "-vision"]["spec"]["ingress"][0]["from"] == [
        {"podSelector": {"matchLabels": {"app": NAME}}}]
    pod = full["Deployment", NAME]["spec"]["template"]["spec"]
    env = {i["name"]: i for i in pod["containers"][0]["env"]}
    assert env["SO_LABEL_VISION_API_KEY"]["valueFrom"]["secretKeyRef"]["name"] == NAME + "-vision-auth"
    assert env["SO_LABEL_VISION_URL"]["value"] == "http://store-organizer-vision:8080/v1/chat/completions"
    for (kind, _), obj in full.items():
        if kind == "PersistentVolumeClaim":
            assert obj["metadata"]["annotations"]["helm.sh/resource-policy"] == "keep"
    vision = full["Deployment", NAME + "-vision"]["spec"]["template"]["spec"]
    source = list(yaml.safe_load_all((ROOT / "k8s/vision/model.yaml").read_text()))[1]["spec"]["template"]["spec"]
    assert vision == source
    with tempfile.TemporaryDirectory() as work:
        temp = Path(work)
        run("helm", "package", CHART, "--destination", work)
        packed = next(temp.glob("*.tgz"))
        assert index(run("helm", "template", NAME, packed, "-n", NS, "--set", "vision.enabled=true"))[
            "ConfigMap", NAME + "-vision-init"]["data"]["weights.py"].strip() == (CHART / "weights.py").read_text().strip()
        # A migration reads only the Ingress, even when other members are invalid YAML.
        src = temp / "input.tar.gz"
        with tarfile.open(src, "w:gz") as archive:
            for filename, body in (("ingress.yaml", yaml.safe_dump(ingress).encode()),
                                   ("secret.yaml", b"FAKE_NEVER_IMPORT: ["), ("configmap.yaml", b"FAKE_NEVER_IMPORT: [")):
                info = tarfile.TarInfo("sample/" + filename)
                info.size = len(body)
                archive.addfile(info, io.BytesIO(body))
        for flag, count in (("--vision", 7), ("--no-vision", 6)):
            target = temp / flag
            out = run(sys.executable, WIZ, "--from-archive", src, "--output", target, "--batch", flag)
            assert "FAKE_NEVER_IMPORT" not in out + "".join(f.read_text() for f in target.iterdir())
            assert all((f.stat().st_mode & 0o077) == 0 for f in target.iterdir())
            docs = index((target / "rendered.yaml").read_text())
            assert len(docs) == count
            assert docs["Ingress", NAME]["metadata"]["annotations"] == expected
            assert docs["Ingress", NAME]["spec"]["tls"] == tls
            assert not any(("PersistentVolumeClaim", NAME + suffix) in docs for suffix in api["CLAIMS"].values())
            run(sys.executable, WIZ, "--batch", "--output", target, ok=False)
        for mode, count in (("external", 8), ("embedded", 9), ("service", 13)):
            target = temp / mode
            run(sys.executable, WIZ, "--output", target, "--namespace", NS, "--batch", "--vision-mode", mode)
            assert len(index((target / "rendered.yaml").read_text())) == count
        run(sys.executable, WIZ, "--batch", "--no-vision", "--vision-mode", "external", ok=False)
        new = temp / "new"
        run(sys.executable, WIZ, "--output", new, "--namespace", NS, "--host", HOST,
            "--vision", "--batch", "--storage-class", "fast","--backup-claim","archive-existing")
        assert "archive-existing" in (new / "rendered.yaml").read_text()
        assert index((new / "rendered.yaml").read_text())["PersistentVolumeClaim", NAME + "-data"][
            "spec"]["storageClassName"] == "fast"
        (new / "rendered.yaml").write_text("tampered")
        run(sys.executable, WIZ, "--apply", new, ok=False)
        with tarfile.open(src, "w:gz") as archive:
            archive.addfile(tarfile.TarInfo("../ingress.yaml"))
        run(sys.executable, WIZ, "--from-archive", src, "--output", temp / "bad", "--batch", ok=False)
    db = {"SO_DATABASE_BACKEND": "postgresql", "POSTGRES_HOST": NAME + "-postgres"}
    token = base64.b64encode(os.urandom(18)).decode()
    api["check_database"](db, token, NAME)
    rejects(api["check_database"], {**db, "SO_DATABASE_BACKEND": "sqlite"}, token, NAME)
    for kind, name in (("Deployment", NAME + "-postgres"), ("Ingress", NAME), ("Service", NAME)):
        expected = full[kind, name]
        current = copy.deepcopy(expected)
        api["check_existing"](current, expected, NS, NAME)
        current["metadata"].setdefault("annotations", {})["meta.helm.sh/release-name"] = "foreign"
        rejects(api["check_existing"], current, expected, NS, NAME)
    current = copy.deepcopy(ingress)
    current["spec"]["tls"][0]["secretName"] = "different"
    rejects(api["check_existing"], current, ingress, NS, NAME)
    print("OK: package, HAProxy, default and dedicated TLS, PVCs, private vision, wizard and rejection checks")


if __name__ == "__main__":
    verify()
