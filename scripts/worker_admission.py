"""Optional Linux co-residency policy for one known small peer. Fail closed."""
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
from urllib.request import urlopen

GIB=1024**3


def output(*args):
    return subprocess.check_output(args,text=True,timeout=4).strip()


def group(pid):
    row=Path(f"/proc/{pid}/cgroup").read_text().strip()
    if not row.startswith("0::/") or "\n" in row:
        raise ValueError("Expected unified cgroups")
    return row[3:]


def memory(path):
    return int((Path("/sys/fs/cgroup")/path.lstrip("/")/"memory.current").read_text())


def permitted(available, peer_memory, own_memory, peer, own, processes, starting):
    if available < (96 if starting else 48)*GIB or peer_memory>=8*GIB or own_memory>=24*GIB:
        return False
    peer_gpu=own_gpu=0
    for path,mib in processes:
        if path==peer:
            peer_gpu+=mib
        elif path==own and not starting:
            own_gpu+=mib
        else:
            return False
    return peer_gpu<8192 and own_gpu<24576


def observe(config, starting):
    if os.uname().nodename!=config["host"]:
        return False
    unit=config["unit"]
    if not re.fullmatch(r"[a-z0-9-]+\.service",unit) or unit=="shadow-comfy.service":
        return False
    uid=os.getuid()
    prefix=f"/user.slice/user-{uid}.slice/user@{uid}.service/app.slice/"
    peer=prefix+unit
    own=prefix+"shadow-comfy.service"
    identity=dict(line.split("=",1) for line in output("systemctl","--user","show",unit,
                  "-p","ControlGroup","-p","ActiveState","-p","MainPID").splitlines())
    if (identity["ActiveState"]!="active" or identity["ControlGroup"]!=peer
            or group(int(identity["MainPID"]))!=peer):
        return False
    if not starting and group(os.getpid())!=own:
        return False
    with urlopen(f"http://127.0.0.1:{int(config['port'])}/ready",timeout=1.5) as response:
        state=json.load(response)
    if state["loaded_model_id"]!=config["model"] or not state["model_load_verified"]:
        return False
    if state["status"] not in (("idle",) if starting else ("idle","busy")):
        return False
    available=int(Path("/proc/meminfo").read_text().split("MemAvailable:")[1].split()[0])*1024
    procs=[]
    for row in output("nvidia-smi","--query-compute-apps=pid,used_memory",
                      "--format=csv,noheader,nounits").splitlines():
        pid,mib=map(int,row.split(","))
        procs.append((group(pid),mib))
    return permitted(available,memory(peer),0 if starting else memory(own),peer,own,procs,starting)


def admit(starting=True):
    try:
        return observe(json.loads(Path(os.environ["SHADOW_PEER_PROFILE"]).read_text()),starting)
    except Exception:
        return False


def supervise(command):
    if not admit():
        raise SystemExit("Admission refused")
    child=subprocess.Popen(command)
    closing=False

    def stop(*_):
        nonlocal closing
        closing=True
    signal.signal(signal.SIGTERM,stop)
    signal.signal(signal.SIGINT,stop)
    try:
        while child.poll() is None and not closing:
            if not admit(False):
                return 2
            time.sleep(1)
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)
    return 0 if closing else child.returncode


if __name__=="__main__":
    raise SystemExit(supervise(sys.argv[1:]))
