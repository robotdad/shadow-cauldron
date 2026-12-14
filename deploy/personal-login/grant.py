"""Private bridge between the authenticated sign-in service and one OS account."""
import os
import socket
import struct

if os.getuid() == 0 or os.environ.get("LISTEN_PID") != str(os.getpid()) or os.environ.get("LISTEN_FDS") != "1":
    raise SystemExit("Requires a per-user systemd socket")

with socket.socket(fileno=3) as listener:
    listener.settimeout(20)
    while True:
        try:
            caller, _ = listener.accept()
        except TimeoutError:
            break
        with caller:
            uid = struct.unpack("3i", caller.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[1]
            if uid != 20193:
                continue
            with socket.socket(socket.AF_UNIX) as issuer:
                issuer.settimeout(4)
                issuer.connect(os.environ["STUDIO_ISSUER"])
                issuer.sendall(b"studio")
                with issuer.makefile("rb") as source:
                    caller.sendall(source.read(32))
