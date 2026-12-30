"""Check the rendered add-on with real containers and disposable credentials in CI."""
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

import yaml


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def render(path):
    return list(yaml.safe_load_all(output("kubectl", "kustomize", path)))


def resource(objects, kind, name):
    return next(x for x in objects if x["kind"] == kind and x["metadata"]["name"] == name)


def wait_for_server(url, container):
    # Docker can reset the forwarded connection before llama-server starts listening.
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        try:
            with urlopen(url + "/health", timeout=3) as response:
                if response.status == 200:
                    return
        except HTTPError as exc:
            if exc.code != 503:
                raise
        except (URLError, ConnectionError, TimeoutError):
            pass
        if output("docker", "inspect", "-f", "{{.State.Running}}", container) != "true":
            status = output("docker", "inspect", "-f", "{{.State.ExitCode}}", container)
            raise RuntimeError(f"Vision container stopped before readiness (exit {status})")
        time.sleep(1)
    raise RuntimeError("The model failed its readiness check after 180 seconds")


def check(work):
    addon = render("k8s/vision")
    stack = render("k8s/overlays/vision")
    model = "store-organizer-vision"
    pod = resource(addon, "Deployment", model)["spec"]["template"]["spec"]
    assert resource(addon, "Service", model)["spec"]["type"] == "ClusterIP"
    assert not any(x["kind"] in {"Ingress", "Secret"} for x in addon)
    assert resource(addon, "NetworkPolicy", model)["spec"]["ingress"][0]["from"] == [
        {"podSelector": {"matchLabels": {"app": "store-organizer"}}}]
    app = resource(stack, "Deployment", "store-organizer")
    fields = {e["name"]: e for e in app["spec"]["template"]["spec"]["containers"][0]["env"]}
    server = pod["containers"][0]
    assert fields["SO_LABEL_VISION_API_KEY"]["valueFrom"] == server["env"][0]["valueFrom"]
    assert fields["SO_LABEL_VISION_URL"]["value"] == "http://store-organizer-vision:8080/v1/chat/completions"
    alias = fields["SO_LABEL_VISION_MODEL"]["value"]
    assert alias == server["args"][server["args"].index("--alias") + 1]
    assert server["volumeMounts"][0]["readOnly"] and not pod["automountServiceAccountToken"]
    init = pod["initContainers"][0]
    cmd = ["docker", "run", "--read-only", "--cap-drop=ALL", "--user", "10001:10001",
           "--security-opt=no-new-privileges", "--tmpfs", "/tmp:rw,size=256m,mode=1777"]
    for file in ("model.gguf", "vision.gguf"):
        (work / file).chmod(0o644)
        cmd.extend(["-v", f"{work / file}:/models/{file}:ro"])
    # No network access: the init container must verify and reuse both pinned files.
    output(*cmd, "--rm", "--network=none", "-v", f"{Path('k8s/vision').resolve()}:/init:ro",
           "--entrypoint", init["command"][0], init["image"], *init["command"][1:])
    os.environ["LLAMA_API_KEY"] = os.environ["SO_LABEL_VISION_API_KEY"]
    container = output(*cmd, "--detach", "-e", "LLAMA_API_KEY", "-e", "HOME=/tmp", "-p", "127.0.0.1::8080",
                       server["image"], *server["args"])
    try:
        addr = output("docker", "port", container, "8080/tcp")
        assert addr.startswith("127.0.0.1:")
        url = "http://" + addr
        wait_for_server(url, container)
        try:
            req = Request(url + "/v1/chat/completions", data=b'{}', headers={"Content-Type": "application/json"})
            urlopen(req, timeout=5).close()
        except HTTPError as exc:
            assert exc.code == 401
        else:
            raise AssertionError("Anonymous API call was accepted")
        os.environ.update(SO_LABEL_VISION_URL=url + "/v1/chat/completions", SO_LABEL_VISION_MODEL=alias)
        subprocess.run([sys.executable, "-m", "scripts.check_vision"], check=True)
    finally:
        output("docker", "rm", "-fv", container)


if __name__ == "__main__":
    check(Path(sys.argv[1]))
