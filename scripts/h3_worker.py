"""Dedicated pull-only H3 worker. Never starts the SDXL or LTX services."""
import argparse
import base64
import json
import os
from pathlib import Path
import subprocess
import time

from remote_worker import Client
from render_pool import H3, h3_plan, require, digest
from storage import FieldStorage
from field_queue import exclusive
from sweep import save_json

LAUNCH = Path(__file__).resolve().parents[1]/"deploy/h3/launch.sh"


def stage(path, job):
    spec = job["motion"]
    require(job["renderer"] == "h3" and spec["kind"] == "flow")
    expected = h3_plan(spec["count"], spec["transitions"], spec["loop"])
    require(all(spec[k] == v for k,v in expected.items()))
    require(type(spec["seed"]) is int and 0 <= spec["seed"] < 2**31 and spec["fps"] == 24)
    (path/"input").mkdir(mode=0o700, parents=True)
    for i in range(spec["count"]):
        name = f"guide{i}.png"
        data = base64.b64decode(job["inputs"][name], validate=True)
        require(digest(data) == spec["hashes"][name])
        (path/"input"/name).write_bytes(data)
    save_json(path/"motion.json", spec)


def result(path, claim):
    def encoded(name):
        return base64.b64encode((path/name).read_bytes()).decode()
    receipt = json.loads((path/"result.json").read_text(encoding="utf8"))
    return dict(**claim,index=0,png=encoded("poster.png"),hash=receipt["hashes"]["poster"],
                h3=encoded("h3.mp4"),receipt=receipt)


class H3Client(Client):
    def poll(self, **claim):
        return self.request("poll", protocol=1, digest=H3, h3=H3, state=self.state, depth=0,
                            lab=False, **claim)

    def cycle(self):
        # Advertise the model even while another job owns the lock. Only claim at standby.
        ready = subprocess.run(["bash", LAUNCH, "probe"],cwd=self.home,timeout=25,
                               stdout=subprocess.DEVNULL).returncode == 0
        self.state = "standby" if ready else "busy"
        packet = self.poll()
        if packet.get("recipe"):
            require(ready and packet["recipe"]["renderer"]=="h3")
            self.execute(packet)  # common heartbeat, lost-lease signal, finish and failure reporting

    def render(self, j, claim, halted):
        path = self.home/"series"/claim["attempt"]
        stage(path, j)
        while not halted.is_set():
            code = self.launch(path, claim, halted)
            if halted.is_set():
                return
            if not code:
                self.deliver(result(path,claim))
                return
            if not self.retry_deferred(path,claim,halted):
                if halted.is_set():
                    return
                raise RuntimeError(f"H3 exited {code}")

    def launch(self, path, claim, halted):
        with subprocess.Popen(["systemd-run","--user","--scope","--quiet",
                               "--property=MemoryHigh=104G","--property=MemoryMax=110G",
                               "--property=MemorySwapMax=0",
                               "--unit=shadow-h3-"+claim["attempt"],"bash",LAUNCH,"once"],cwd=path) as proc:
            while proc.poll() is None:
                if halted.wait(1):
                    (path/"cancel").touch()
                    break
            return proc.wait()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config",type=Path)
    parser.add_argument("--once",action="store_true")
    args=parser.parse_args()
    os.umask(0o077)
    runtime=Path(os.environ["SHADOW_H3_HOME"]).resolve()
    require((runtime/"config.sh").is_file() and (runtime/"verified-h3-v1").is_file())
    client=H3Client(json.loads(args.config.read_text(encoding="utf8")))
    with exclusive(FieldStorage(client.home,{}),"remote-renderer",False):
        while True:
            try:
                client.cycle()
            except Exception as exc:
                if args.once:
                    raise
                print("H3 waiting",type(exc).__name__,flush=True)
            if args.once:
                break
            time.sleep(8)


if __name__=="__main__":
    main()
