"""Socket-activated code delivery. Each instance runs as exactly one host user."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
from pathlib import Path
import re
import socket
import stat
import tempfile
import time

DIRECTORY = Path.home() / "Shadow Cauldron"
DESTINATION = DIRECTORY / "Sign in.txt"
ISSUER = os.environ["STUDIO_ISSUER"]
ORIGIN = os.environ["STUDIO_ORIGIN"]


def deliver():
    directory = DIRECTORY.lstat()
    if (not stat.S_ISDIR(directory.st_mode) or directory.st_uid != os.getuid()
            or directory.st_mode & 0o077):
        raise PermissionError("Expected a private, user-owned directory")
    with socket.socket(socket.AF_UNIX) as peer:
        peer.settimeout(4)
        peer.connect(ISSUER)
        peer.sendall(b"studio")
        with peer.makefile("rb") as stream:
            code = stream.read(32).decode("ascii")
    if not re.fullmatch(r"[A-Z2-9]{4}(?:-[A-Z2-9]{4}){3}", code):
        raise ValueError("Host did not grant a code")
    with tempfile.NamedTemporaryFile(dir=DIRECTORY, mode="w", delete=False) as out:
        out.write(f"Shadow Cauldron\n\n{code}\n\nUse only at {ORIGIN} within two minutes.\n"
                  "Do not share this code. Ignore it if you did not request it.\n")
    os.replace(out.name, DESTINATION)
    return DESTINATION.lstat().st_ino


class Endpoint(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        if (self.path != "/request" or self.headers.get_all("Origin") != [ORIGIN]
                or self.headers.get_all("X-Field") != ["1"]):
            return self.send_error(403)
        now = time.monotonic()
        if now >= self.server.retry:
            try:
                self.server.written = deliver()
            except (OSError, ValueError):
                return self.send_error(503)
            self.server.retry = now + 30
            self.server.expiry = now + 120
        self.send_response(204)
        self.end_headers()


class LocalServer(HTTPServer):
    address_family = socket.AF_UNIX

    def get_request(self):
        conn, _ = self.socket.accept()
        conn.settimeout(5)
        return conn, ("localhost", 0)


if __name__ == "__main__":
    if os.getuid() == 0 or os.environ.get("LISTEN_PID") != str(os.getpid()) or os.environ.get("LISTEN_FDS") != "1":
        raise SystemExit("Use a per-user systemd socket")
    with LocalServer("", Endpoint, bind_and_activate=False) as server:
        server.socket.close()
        server.socket = socket.socket(fileno=3)
        server.timeout = 2
        server.retry = 0
        server.expiry = time.monotonic() + 10
        server.written = None
        while time.monotonic() < server.expiry:
            server.handle_request()
        if server.written is not None:
            try:
                if DESTINATION.lstat().st_ino == server.written:
                    DESTINATION.unlink()
            except FileNotFoundError:
                pass
