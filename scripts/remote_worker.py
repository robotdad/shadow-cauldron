"""Outbound-only SDXL worker. One whole field per lease, one Comfy prompt at a time."""
import argparse
import base64
import hashlib
import hmac
import http.client
from ipaddress import ip_address
import json
import os
from pathlib import Path
import re
import socket
import ssl
import subprocess
import threading
import time
from urllib.parse import urlsplit

from PIL import Image
import field_worker as fw
from field_spec import cells, prompt_source, MODEL
from render_pool import DIGEST, digest, require
from storage import FIELD_ID, FieldStorage
from sweep import api, save_json, sha256


class Client:
    def __init__(self, config):
        self.cfg=config
        self.url=urlsplit(config["origin"])
        require(self.url.scheme=="https" and self.url.hostname and not self.url.path)
        address=os.environ.get('SHADOW_COORDINATOR_IP') or config.get('address')
        self.address=str(ip_address(address)) if address else None
        self.home=Path(config["state"]).expanduser().resolve()
        self.home.mkdir(mode=0o700,parents=True,exist_ok=True)
        self.owned=False
        self.idle=time.monotonic()
        self.lab=False
        self.service=config.get("service")
        self.state="unavailable"
        self.depth=0

    def request(self, op, **data):
        # Appliances can use private certificates. Pin before sending credentials.
        context=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname=False
        context.verify_mode=ssl.CERT_NONE
        conn=http.client.HTTPSConnection(self.url.hostname,self.url.port,context=context,timeout=25)
        try:
            if self.address:
                # Route only the TCP connection. Keep the configured TLS name and HTTP Host.
                with socket.create_connection((self.address,conn.port),timeout=conn.timeout) as raw:
                    conn.sock=context.wrap_socket(raw,server_hostname=self.url.hostname)
            else:
                conn.connect()
            require(hmac.compare_digest(digest(conn.sock.getpeercert(binary_form=True)),self.cfg["certificate"]))
            conn.auto_open=False
            conn.request("POST","/render/v1",json.dumps(dict(op=op,**data)).encode(),
                         {"Content-Type":"application/json","X-Worker":self.cfg["name"],
                          "X-Render-Key":self.cfg["key"]})
            response=conn.getresponse()
            if response.status!=200:
                raise OSError("Coordinator HTTP "+str(response.status))
            return json.loads(response.read(45*1024*1024))
        finally:
            conn.close()

    def poll(self,**claim):
        return self.request("poll",protocol=1,depth=self.depth,state=self.state,
                            digest=DIGEST,lab=self.lab,**claim)

    def admitted(self):
        if not self.service:
            return False
        if os.environ.get("SHADOW_PEER_PROFILE"):
            from worker_admission import admit
            return admit()
        apps=subprocess.check_output(["nvidia-smi","--query-compute-apps=pid",
                                      "--format=csv,noheader"],timeout=6)
        free=int(Path("/proc/meminfo").read_text().split("MemAvailable:")[1].split()[0])
        return not apps.strip() and free>=96*1024*1024

    def capacity(self):
        self.depth=0
        self.state="unavailable"
        try:
            q=api("queue")
        except (OSError,ValueError):
            if self.admitted():
                self.state="standby"
                self.lab=True
            return
        if self.service and not self.owned:
            return
        self.depth=sum(len(q[k]) for k in ("queue_pending","queue_running"))
        if self.depth:
            self.state="busy"
            return
        if MODEL not in api("object_info/CheckpointLoaderSimple")["CheckpointLoaderSimple"]["input"]["required"]["ckpt_name"][0]:
            return
        self.lab="LabStudySampler" in api("object_info/LabStudySampler")
        self.state="ready"

    def cycle(self):
        self.capacity()
        if self.owned and self.state=="ready" and time.monotonic()-self.idle>180:
            subprocess.run(["systemctl","--user","stop",self.service],check=True,timeout=65)
            self.owned=False
            return
        packet=self.poll()
        if packet.get("wake") and self.state=="standby" and self.admitted():
            subprocess.run(["systemctl","--user","start",self.service],check=True,timeout=60)
            self.owned=True
            self.idle=time.monotonic()
            return
        if packet.get("recipe"):
            self.execute(packet)
            self.idle=time.monotonic()

    def execute(self,packet):
        j=packet["recipe"]
        require(FIELD_ID.fullmatch(j["id"]) and re.fullmatch("[a-f0-9]{48}",packet["attempt"]))
        claim=dict(id=j["id"],attempt=packet["attempt"])
        done=threading.Event()
        halted=threading.Event()

        def beat():
            while not done.wait(10):
                try:
                    if self.poll(**claim)["status"]!="running":
                        halted.set()
                except Exception:
                    halted.set()

        t=threading.Thread(target=beat,daemon=True)
        t.start()
        try:
            self.render(j,claim,halted)
            self.request("finish",**claim)
        except Exception as exc:
            print("Field interrupted",j["id"],type(exc).__name__,flush=True)
            # A lost Comfy connection can leave a submitted graph in flight.
            # Let the coordinator expire that lease without redispatching.
            if not isinstance(exc,(OSError,http.client.HTTPException)):
                self.request("fail",**claim)
        finally:
            done.set()
            t.join(timeout=30)

    def render(self,j,claim,halted):
        fw.STORE=FieldStorage(self.home/claim["attempt"],{})
        path=fw.STORE.create(j["id"])
        for sub in ("images","noise","graphs","metadata","inputs"):
            (path/sub).mkdir()
        save_json(path/"lease.json",claim)
        graph=None
        ctx={}
        mask=j.pop("mask",None)
        if j["mode"]=="prompt":
            x=prompt_source(j)
            graph,ctx=fw.fresh_graph(j,x)
        else:
            x=j.pop("source")
            raw=base64.b64decode(j.pop("png"),validate=True)
            require(digest(raw)==j["parentHash"]==x["hash"])
            parent=path/"inputs/parent.png"
            parent.write_bytes(raw)
            x["model"]=MODEL
            if x.get("imported"):
                x["params"]=x["branchDefaults"]
            if j["mode"]=="replay":
                with Image.open(parent) as img:
                    data=json.loads(img.info["experiment"])
                graph,ctx=data["generation_graph"],data["context"]
                require(data["runtime"]["checkpoint_sha256"]==DIGEST)
                require(graph["1"]["inputs"]["ckpt_name"]==MODEL)
                allowed={"1":{"CheckpointLoaderSimple"},"2":{"CLIPTextEncode"},"3":{"CLIPTextEncode"},
                         "4":{"EmptyLatentImage","VAEEncode"},"5":{"KSampler","LabStudySampler"},
                         "6":{"VAEDecode"},"7":{"SaveImage"},"8":{"LoadImage"},"9":{"LoadImage"},
                         "10":{"ImageToMask"},"11":{"SetLatentNoiseMask"},"12":{"ImageCompositeMasked"},
                         "13":{"LoadImage"},"25":{"SaveImage"}}
                for n,node in graph.items():
                    require(node["class_type"] in allowed[n])
                for n,key in (("8","source"),("9","mask"),("13","plate")):
                    if n in graph:
                        img=base64.b64decode(ctx[key+"_png_base64"],validate=True)
                        graph[n]["inputs"]["image"]=fw.comp.stage(j["id"],img)
            elif j["mode"]=="seed":
                graph,ctx,x=fw.comp.seed_graph(j,x,path)
            else:
                graph,ctx,x=fw.comp.create(j,x,parent,path,mask)
                x.pop("plate",None)
                if mask and "plate" in mask:
                    ctx["plate"]=x["plate"]=fw.geometry.recipe(mask["plate"])
        for i,changes in enumerate(cells(j)):
            if halted.is_set() or self.poll(**claim)["status"]!="running":
                break
            q=api("queue")
            if q["queue_pending"] or q["queue_running"]:
                raise RuntimeError("Local runtime became busy")
            start=time.monotonic()
            result=fw.generate(j,x,graph,ctx,i,changes,mask)
            receipt=json.loads((path/f"graphs/{i:03d}-submitted.json").read_text())
            noise=path/f"noise/{i:03d}.png"
            payload=dict(**claim,index=i,hash=result["hash"],seconds=time.monotonic()-start,
                         png=base64.b64encode((path/f"images/{i:03d}.png").read_bytes()).decode(),
                         noise=base64.b64encode(noise.read_bytes()).decode() if noise.exists() else None,
                         receipt=receipt["prompt_id"])
            for retry in range(4):
                try:
                    require(self.request("image",**payload)["accepted"]==i)
                    break
                except OSError:
                    if retry==3:
                        raise
                    time.sleep(2**retry)
            print("Delivered",j["id"],i,flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config",type=Path)
    parser.add_argument("--once",action="store_true")
    args=parser.parse_args()
    os.umask(0o077)
    cfg=json.loads(args.config.read_text(encoding="utf8"))
    client=Client(cfg)
    fw.WORKER=cfg["name"]
    with fw.queue.exclusive(FieldStorage(client.home,{}),"remote-renderer",False):
        if cfg.get("revision"):
            fw.lab.RUNTIME_INFO=dict(model=MODEL,worker=fw.WORKER,checkpoint_sha256=sha256(fw.FORGE/MODEL),
                                     comfy_revision=cfg["revision"],resolution=768,
                                     runner_sha256=sha256(Path(__file__)),
                                     lab_node_sha256=sha256(fw.ROOT/"scripts/lab_nodes.py"))
        require(fw.runtime_info()["checkpoint_sha256"]==DIGEST)
        print("Verified SDXL on",fw.WORKER,flush=True)
        while True:
            try:
                client.cycle()
            except Exception as exc:
                if args.once:
                    raise
                print("Worker waiting",type(exc).__name__,flush=True)
            if args.once:
                return
            time.sleep(6)


if __name__=="__main__":
    main()
