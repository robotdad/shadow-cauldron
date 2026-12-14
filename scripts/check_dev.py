"""Exercise the disposable studio, optionally with a Chromium executable."""
import json
import subprocess
import sys
import tempfile
import threading
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError

import dev_studio as dev


class CheckServer(dev.ThreadingHTTPServer):
    def serve_forever(self):
        thread = threading.Thread(target=super().serve_forever)
        thread.start()
        try:
            check()
        finally:
            self.shutdown()
            thread.join()


def check():
    origin = "http://" + dev.HOST
    def get(path, host=dev.HOST):
        headers = {"Host":host, "X-Forwarded-User":"owner", "Ugreen-User-ID":"1"}
        with urlopen(Request(origin + path, headers=headers), timeout=5) as response:
            return response.read()

    assert b'"provider": "development"' in get("/")
    assert b'"shared": true' in get("/shared/")
    assert json.loads(get("/api/fields")) == []
    assert json.loads(get("/api/storage"))["curiosities"] is None
    assert not json.loads(get("/api/worker"))["configured"]
    guide = "/diffusion-experiments/field-guide/"
    catalog = json.loads(get(guide + "catalog.js").split(b"=", 1)[1])
    assert list(catalog) == ["seedplates"] and len(catalog["seedplates"]) == 6
    try:
        get("/api/fields", "studio.example.test")
        raise AssertionError("Unexpected host accepted")
    except HTTPError as exc:
        assert exc.code == 403

    if len(sys.argv) > 1:
        for path, label in [("/", "Personal"), ("/shared/", "Shared")]:
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
                result = subprocess.run([sys.argv[1], "--headless", "--no-first-run",
                    "--disable-background-networking", "--user-data-dir=" + profile,
                    "--dump-dom", "--virtual-time-budget=2500", origin + path],
                    capture_output=True, timeout=30, check=True)
                time.sleep(1)
                page = result.stdout.decode("utf-8")
                assert "Temporary" in page and "Switch studio · " + label in page
                assert "seedplates/images/" in page
                print("Browser rendered", label)
    print("Verified disposable development studio and six isolated starters.")


if __name__ == "__main__":
    dev.serve(CheckServer)
