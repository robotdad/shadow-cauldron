"""Test an installed CLI on macOS or Linux with loopback port 8191 free."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.parse import urljoin
from urllib.request import build_opener, ProxyHandler, Request

ORIGIN = "http://127.0.0.1:8191"
GUIDE = "/diffusion-experiments/field-guide/"
http = build_opener(ProxyHandler({}))


def request(path, body=None):
    data = None if body is None else json.dumps(body).encode()
    headers = {"Origin": ORIGIN, "Content-Type": "application/json", "X-Field": "1"}
    with http.open(Request(ORIGIN + path, data, headers), timeout=10) as response:
        return response.read()


def save(parent):
    result = json.loads(request("/api/print", dict(
        action="save", file=parent["file"], hash=parent["hash"],
        settings=dict(plate=dict(family="orbit"), palette="Orchid"))))
    return json.loads(request("/api/resolve", dict(url=result["url"])))["image"]


def verify(root):
    executable = shutil.which("shadow-cauldron")
    if not executable:
        raise SystemExit("Activate the installed environment first")
    env = {k:v for k,v in os.environ.items() if not k.startswith(("SHADOW_", "CURIOSITIES_", "PYTHONPATH"))}
    args = [executable, "--home", str(root / "Test library")]

    @contextmanager
    def studio():
        with subprocess.Popen([*args, "serve"], cwd=root, env=env, text=True,
                              stdout=subprocess.PIPE) as server:
            try:
                # Require our own process to bind before contacting any local service.
                assert server.stdout.readline().strip() == "Field ready at " + ORIGIN + "/"
                yield
            finally:
                if server.poll() is None:
                    server.terminate()
                    server.wait(timeout=10)

    subprocess.run([*args, "init"], cwd=root, env=env, check=True)
    assert subprocess.run([*args, "init"], cwd=root, env=env).returncode != 0
    with studio():
        assert b"Shadow Cauldron" in request("/")
        assert request(GUIDE + "studio.js")
        catalog = json.loads(request(GUIDE + "catalog.js").split(b"=", 1)[1])
        assert len(catalog["starter"]) == 6
        first = save(catalog["starter"][0])
    with studio():
        png = request(urljoin(GUIDE, first["file"]))
        assert hashlib.sha256(png).hexdigest() == first["hash"]
        child = save(first)
        fields = json.loads(request("/api/fields"))
        assert len(fields) == 2
        assert any(f["id"] == child["k"] and f["parentRun"] == first["k"] for f in fields)
    print("Installed CLI, six starters, print, restart, pixel hash and child lineage passed.")


if __name__ == "__main__":
    if os.name == "nt":
        raise SystemExit("Run this subprocess test on macOS or Linux.")
    with tempfile.TemporaryDirectory() as tmp:
        verify(Path(tmp))
