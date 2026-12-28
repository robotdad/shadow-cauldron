"""Linux GPU admission. Probes only observe. Launches must win the real flock."""
import fcntl
import os
from pathlib import Path
import sys
import time

LOCK = Path.home() / ".cache/comfyui-worker/gpu.lock"
BUSY = ".gpu-deferred"


def holder(info):
    """Match device and inode, ignoring blocked waiters and unrelated files."""
    target = os.major(info.st_dev), os.minor(info.st_dev), info.st_ino
    with open("/proc/locks", encoding="ascii") as locks:
        for line in locks:
            fields = line.split()
            if len(fields) < 6 or fields[1] != "FLOCK":
                continue
            major, minor, inode = fields[5].split(":")
            if (int(major, 16), int(minor, 16), int(inode)) == target:
                return int(fields[4])
    return None


def available():
    try:
        return holder(LOCK.stat()) is None
    except (OSError, ValueError):
        return False


def describe(info):
    try:
        pid = holder(info)
        if pid is not None and pid > 0:
            comm = Path(f"/proc/{pid}/comm").read_text().strip()
            return f"pid={pid} comm={ascii(comm)}"
    except (OSError, ValueError):
        pass
    return "owner unavailable"


def acquire(fd, *, attempt=False, timeout=5.0):
    """Wait only before launch. Signal a safe retry only in a fresh attempt folder."""
    info = os.fstat(fd)
    if not os.path.samestat(info, LOCK.stat()):
        raise ValueError("Wrong GPU lock descriptor")
    deadline = time.monotonic() + timeout
    busy = False
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            if not busy:
                print("GPU lock busy:", describe(info), file=sys.stderr, flush=True)
                busy = True
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                print("GPU launch deferred:", describe(info), file=sys.stderr, flush=True)
                if attempt:
                    Path(BUSY).touch(mode=0o600, exist_ok=False)
                return False
            time.sleep(min(.1, remaining))


if __name__ == "__main__":
    mode, *command = sys.argv[1:]
    if mode == "probe":
        ok = available()
    elif mode == "verify":
        info = os.fstat(9)
        ok = os.path.samestat(info, LOCK.stat()) and holder(info) == os.getppid()
    elif mode in ("attempt", "wake"):
        # Keep the owning PID alive. If it exits, an inherited flock can
        # still block launches but disappear from /proc/locks.
        if not command:
            raise SystemExit(2)
        ok = acquire(9, attempt=mode == "attempt")
        if ok:
            os.set_inheritable(9, True)
            os.execvp(command[0], command)
    else:
        raise SystemExit(2)
    raise SystemExit(0 if ok else 75)
