"""Isolated server and optional browser checks. No credential, renderer or model."""
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import dev_studio as dev
import plate_assistant as api
from plate_proposals import variants, validate
from studios import Studio

PLATE = dict(family="harmonic", ratio="3:2", depth=4, phase=15, weight=3)
CHAT = "a"*32
ASK = dict(action="ask", chat=CHAT, version=0, plate=PLATE, prompt="Four phases")
READ = dict(action="history", chat=CHAT)


def fake(data, model):
    assert set(data) == {"plate", "context", "request", "previous"}
    if data["request"] == "offline":
        raise OSError("private diagnostic")
    if data["request"] == "depth":
        return dict(reply="Depth.", plates=variants(data, 3, "depth", "2,4,6"))
    return dict(reply="Four phases with the same ratio, depth and line width.",
                interrupted=data["request"] == "interrupted",
                plates=variants(data, 0, "phase", "0,22.5,45,67.5"))


def check_scope():
    a = Studio("first", session="1", provider="development")
    b = Studio("second", session="2", provider="development")
    first = api.handle(a, dict(ASK, prompt="interrupted"))
    assert first[0] == 200 and first[1]["turns"][0]["interrupted"]
    assert not api.handle(b, READ)[1]["turns"]
    assert api.handle(b, ASK)[0] == 200
    assert not api.handle(b, READ)[1]["turns"][0].get("interrupted")
    assert api.handle(a, READ)[1]["turns"][0]["interrupted"]
    assert not api.handle(Studio("first",session="3",provider="development"), READ)[1]["turns"]
    assert api.handle(Studio("first", shared=True, provider="development"), ASK)[0] == 403
    assert api.handle(Studio("first", readonly=True, provider="development"), ASK)[0] == 403
    assert api.handle(Studio("first", provider="host"), ASK)[0] == 403
    assert api.handle(a, ASK)[0] == 409
    status, result = api.handle(a, dict(ASK, version=1, prompt="depth"))
    assert status == 200 and result["turns"][1]["plates"][0] == dict(PLATE, phase=45, depth=2)
    with patch.object(api, "monotonic", return_value=api.monotonic()+api.TTL+1):
        assert not api.handle(a, READ)[1]["turns"]
        assert api.handle(a, dict(ASK, version=2))[0] == 409
    for bad in [dict(PLATE, ratio="4:2"),dict(PLATE,depth=True),dict(PLATE,phase=float("nan")),
                dict(PLATE, family="bad"),dict(PLATE, url="file"),dict(PLATE,weight=45)]:
        try:
            validate(bad)
        except ValueError:
            continue
        raise AssertionError(bad)
    print("Checked identity, studio, expiry, version, prior option and invalid inputs.")


class TestServer(dev.ThreadingHTTPServer):
    def serve_forever(self):
        thread = threading.Thread(target=super().serve_forever)
        thread.start()
        try:
            root = "http://"+dev.HOST

            def post(data, code, prefix="", origin=root):
                headers = {"Content-Type":"application/json", "Origin":origin, "X-Field":"1"}
                req = Request(root+prefix+"/api/assistant", json.dumps(data).encode(), headers)
                try:
                    with urlopen(req, timeout=10) as response:
                        assert response.status == code
                        return json.load(response)
                except HTTPError as exc:
                    assert exc.code == code, exc.code
                    assert b"private diagnostic" not in exc.read()

            post(ASK, 403, "/shared")
            post(ASK, 403, origin="http://other.invalid")
            post(dict(ASK, user="first"), 400)
            post(dict(ASK, prompt="offline"), 503)
            result = post(ASK, 200)
            assert result["turns"][0]["plates"][1]["phase"] == 22.5
            post(dict(READ, action="clear"), 200)
            assert not post(READ, 200)["turns"]
            print("Checked HTTP isolation, assistant unavailable, recovery, clear.")
            if len(sys.argv)>1:
                subprocess.run([sys.argv[1], "-B", str(Path(__file__).with_name("check_assistant_browser.py")), root],
                               timeout=140, check=True)
        finally:
            self.shutdown()
            thread.join()


if __name__ == "__main__":
    with patch.dict(os.environ, SHADOW_ASSISTANT_PYTHON="fixture"), patch.object(api, "invoke", fake):
        check_scope()
        dev.serve(TestServer)
