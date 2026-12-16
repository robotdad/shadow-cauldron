"""Optional sign-in frontend. No changes to the studio's identity or storage model."""
import hashlib
import http.client
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import socket
import sqlite3
import sys
import time
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / "libs"), str(HERE)]
import nas
SESSION = "__Host-sc"
DEVICE = "__Host-sc-device"
MONTH = 30 * 86400
GUIDE = "/diffusion-experiments/field-guide/studio.html"


def digest(text):
    return hashlib.sha256(text.encode()).digest()


def require(condition):
    if not condition:
        raise ValueError("Denied")


class Studio(http.client.HTTPConnection):
    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.settimeout(6)
        self.sock.connect("/run/shadow-auth-sockets/studio.sock")


class Auth:
    def __init__(self, config, path):
        self.origin = config["origin"]
        url = urlsplit(self.origin)
        require(url.scheme == "https" and self.origin == "https://" + url.netloc)
        self.host = url.netloc
        self.accounts = config["accounts"]
        require(all(re.fullmatch(r"[A-Za-z0-9_-]+", name) for name in self.accounts.values()))
        self.admins = frozenset(config.get("update_admins", []))
        require(self.admins <= self.accounts.keys())
        self.pin = config.get("certificate_sha256")
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS devices (token BLOB PRIMARY KEY, name TEXT, expires INTEGER);
        """)
        self.failures = {}

    def call(self, session, path, data=None):
        conn = Studio(self.host)
        try:
            headers = {"Origin": self.origin, "Content-Type":"application/json", "X-Field":"1",
                       "Cookie": SESSION + "=" + session}
            conn.request("GET" if data is None else "POST", path,
                         None if data is None else json.dumps(data), headers)
            response = conn.getresponse()
            return response.status, response.read(), response.getheader("Set-Cookie")
        finally:
            conn.close()

    def identify(self, session):
        if not session:
            return None
        status, html, _ = self.call(session, GUIDE)
        state = re.search(rb"window.shadowStudio=(.*?)</script>", html)
        if status == 200 and state:
            profile = json.loads(state[1])
            if profile.get("provider") == "host" and not profile["readonly"]:
                require(profile["user"] in self.accounts)
                return profile["user"]
        return None

    def grant(self, user):
        # OS-specific socket instances run as the configured account. Their
        # issuer never accepts a username, password or browser-supplied UID.
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(6)
            sock.connect("/run/shadow-grant-" + self.accounts[user] + ".sock")
            with sock.makefile("rb") as stream:
                return stream.read(32).decode("ascii")

    def redeem(self, code, expected=None):
        status, _, cookie = self.call("", "/api/login", {"code":code})
        require(status == 204 and cookie)
        session = SimpleCookie(cookie)[SESSION].value
        user = self.identify(session)
        if not user or (expected and user != expected):
            self.call(session, "/api/logout", {})
            raise ValueError("Invalid account")
        return user, session, cookie

    def process(self, action, body, cookies, output):
        def read(key):
            return cookies[key].value if key in cookies else ""

        def write(key, value, age):
            output.append(f"{key}={value}; Secure; HttpOnly; SameSite=Strict; Path=/; Max-Age={age}")

        now = time.monotonic()
        session, device = read(SESSION), digest(read(DEVICE))
        db = self.db
        db.execute("DELETE FROM devices WHERE expires<=?", (int(time.time()),))
        if action in ("admin", "updates"):
            user = self.identify(session)
            if action == "admin":
                return {"updates":user in self.admins}
            require(user in self.admins)
            request = body.get("action")
            if request is not None:
                require(request in ("stable", "manual", "preview", "check", "install", "rollback"))
                flag = Path("/run/shadow-auth-state") / ("update." + request)
                try:
                    flag.touch(mode=0o600, exist_ok=False)
                except FileExistsError:
                    pass
            state = json.loads((HERE / "update/status.json").read_text())
            return {key:state.get(key) for key in (
                "channel", "phase", "current", "previous", "available", "history", "checked")}
        if action == "logout":
            db.execute("DELETE FROM devices WHERE token=?", (device,))
            self.call(session, "/api/logout", {})
            write(DEVICE, "", 0)
            write(SESSION, "", 0)
            return {}
        if action in ("resume", "status", "forget"):
            user = self.identify(session)
            if action == "forget":
                require(user)
                db.execute("DELETE FROM devices WHERE name=?", (user,))
                write(DEVICE, "", 0)
                return {}
            if user:
                return dict(user=user)
            require(action == "resume")
            row = db.execute("SELECT name,expires FROM devices WHERE token=?", (device,)).fetchone()
            if not row:
                return {}
            expected, expires = row
            require(expected in self.accounts)
            code = self.grant(expected)
        elif action == "password":
            expected = body["account"].strip().lower()
            require(self.pin and expected in self.accounts)
            failed = [t for t in self.failures.get(expected, []) if now-t < 900]
            require(len(failed) < 4)
            self.failures[expected] = failed + [now]
            require(nas.authenticate(self.accounts[expected], body["password"], self.pin))
            self.failures.pop(expected, None)
            code = self.grant(expected)
        elif action == "code":
            expected, code = body["account"].strip().lower(), body["code"]
            require(expected in self.accounts)
        else:
            raise ValueError("Unknown action")
        user, token, cookie = self.redeem(code, expected)
        if action != "resume":
            expires = int(time.time()) + MONTH if body.get("remember") is True else 0
        db.execute("DELETE FROM devices WHERE token=?", (device,))
        if expires:
            new = secrets.token_urlsafe(32)
            db.execute("INSERT INTO devices VALUES (?,?,?)", (digest(new), user, expires))
            write(DEVICE, new, max(0, expires-int(time.time())))
        else:
            write(DEVICE, "", 0)
        if session and session != token:
            self.call(session, "/api/logout", {})
        output.append(cookie)
        return dict(user=user)


class Endpoint(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        auth = self.server.auth
        if (self.headers.get_all("Origin") != [auth.origin] or self.headers.get_all("Host") != [auth.host]
                or self.headers.get_all("X-Field") != ["1"]
                or self.headers.get_all("Content-Type") != ["application/json"]
                or not re.fullmatch("/auth/[a-z]+", self.path)):
            return self.send_error(403)
        output = []
        action = self.path[6:]
        try:
            length = int(self.headers["Content-Length"])
            require(0 < length <= 65536)
            body = json.loads(self.rfile.read(length))
            require(isinstance(body, dict))
            result = auth.process(action, body, SimpleCookie(self.headers.get("Cookie", "")), output)
        except Exception as exc:
            # No request data, assertion payloads, credentials or exception messages.
            print("Sign-in request declined", action, type(exc).__name__, file=sys.stderr)
            return self.send_error(401)
        data = json.dumps(result).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        for header in output:
            self.send_header("Set-Cookie", header)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class Local(HTTPServer):
    address_family = socket.AF_UNIX

    def get_request(self):
        conn, _ = self.socket.accept()
        conn.settimeout(10)
        return conn, ("localhost", 0)


if __name__ == "__main__":
    require(os.getuid() == 20193 and os.environ["LISTEN_PID"] == str(os.getpid())
            and os.environ.get("LISTEN_FDS") == "1")
    with Local("", Endpoint, bind_and_activate=False) as server:
        server.socket.close()
        server.socket = socket.socket(fileno=3)
        server.auth = Auth(json.loads((HERE / "auth.json").read_text()), "/run/shadow-auth-state/devices.db")
        server.serve_forever()
