"""Outbound-only SDXL and optional Ideogram worker. One field per lease."""
import argparse
import base64
import hashlib
import hmac
import http.client
import io
from ipaddress import ip_address
import json
import os
from pathlib import Path
import re
import shutil
import socket
import ssl
import subprocess
import threading
import time
from urllib.parse import urlsplit

from PIL import Image
import field_worker as fw
from field_spec import cells, prompt_source, MODEL
from render_pool import MOTION, DIGEST, EDIT_REVISION, EDIT_LIMIT, digest, require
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
        root=config.get("ideogram") or os.environ.get("SHADOW_IDEOGRAM_HOME")
        motion=os.environ.get("SHADOW_LTX_HOME")
        self.design=Path(__file__).with_name("design_revision.py")
        self.design_python=self.design.parent.parent/"design-env/bin/python"
        self.motion=Path(motion).expanduser().resolve() if motion else None
        self.edits=Path(root).expanduser().resolve() if root else None
        self.owned=False
        self.idle=time.monotonic()
        self.lab=False
        self.service=config.get("service")
        self.state="unavailable"
        self.depth=0

    def request(self, op, **data):
        cert=self.cfg.get("certificate","")
        if cert=="system":
            context=ssl.create_default_context()
            context.minimum_version=ssl.TLSVersion.TLSv1_2
        else:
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
            if cert!="system":
                require(isinstance(cert,str) and len(cert)==64 and hmac.compare_digest(digest(conn.sock.getpeercert(binary_form=True)),cert))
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
        options={}
        if self.edits and (self.edits/"hosted-render.py").is_file():
            options["ideogram"]=EDIT_REVISION
            if self.design.is_file() and self.design_python.is_file():
                options["design"]=1
            if self.motion and (self.motion/"verified.txt").is_file() and (self.motion/"render.py").is_file():
                options["ltx"]=MOTION
                if (self.motion/"keyframes-v1").is_file():
                    options["keyframes"]=1
            if not claim and self.state=="standby":
                try:
                    probe=subprocess.check_output(["/usr/bin/python3","guard.py","probe"],cwd=self.edits,
                                                  stderr=subprocess.DEVNULL,timeout=8,text=True)
                    options["editGiB"]=float(probe.strip().split()[-1])
                except (OSError,ValueError,IndexError,subprocess.SubprocessError):
                    pass  # A failed admission probe never enables an edit.
        return self.request("poll",protocol=1,depth=self.depth,state=self.state,**options,
                            digest=DIGEST,lab=self.lab,**claim)

    def admitted(self):
        if not self.service:
            return False
        from gpu_lock import available
        from worker_admission import admit
        return available() and admit()

    def retry_deferred(self, path, claim, halted):
        """Only the guard can certify that the renderer never started."""
        marker = path / ".gpu-deferred"
        if not marker.is_file():
            return False
        marker.unlink()
        print("GPU busy, deferring", claim["id"], flush=True)
        from gpu_lock import available
        while not halted.wait(2):
            if not available():
                continue
            # Retain the current claim and heartbeat. Never replay a lost attempt.
            if self.poll(**claim)["status"] != "running":
                halted.set()
                break
            return not halted.is_set()
        return False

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
            if j.get("renderer")=="ltx":
                self.animate(j,claim,halted)
            elif j.get("renderer")=="ideogram":
                self.transform(j,claim,halted)
            else:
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
            self.deliver(payload)

    def deliver(self,payload):
        for retry in range(4):
            try:
                require(self.request("image",**payload)["accepted"]==payload["index"])
                break
            except OSError:
                if retry==3:
                    raise
                time.sleep(2**retry)
        print("Delivered",payload["id"],payload["index"],flush=True)

    def animate(self,j,claim,halted):
        spec=j["motion"]
        count=spec["count"]
        guided=spec.get("kind")=="keyframes"
        require(self.motion and self.state=="standby" and type(count)==int)
        require((1<=count<=5 and spec["frames"]==57) if guided else 2<=count<=16)
        require(isinstance(spec["prompt"],str) and 1<=len(spec["prompt"])<=1200
                and type(spec["seed"])==int and 0<=spec["seed"]<2**31)
        path=self.motion/"series"/claim["attempt"]
        path.mkdir(parents=True,mode=0o700)
        for name in ("guard.py","models","venv","render.py","versions.txt","verified.txt"):
            (path/name).symlink_to(self.motion/name)
        for i in range(count):
            for kind in (("guide",) if guided else ("guide","still")):
                name=f"{kind}{i}.png"
                raw=base64.b64decode(j["inputs"][name],validate=True)
                require(digest(raw)==spec["hashes"][name])
                with Image.open(io.BytesIO(raw)) as im:
                    require(im.format=="PNG" and im.size==(512,512))
                    im.verify()
                (path/name).write_bytes(raw)
        save_json(path/"lease.json",claim)
        save_json(path/"motion.json",spec)
        if halted.is_set():
            return
        while not halted.is_set():
            try:
                subprocess.run(["bash",self.motion/"launch.sh","motion"],cwd=path,check=True,timeout=7350)
                break
            except subprocess.CalledProcessError:
                if not self.retry_deferred(path,claim,halted):
                    if halted.is_set():
                        return
                    raise
        if halted.is_set():
            return
        def encoded(name):
            return base64.b64encode((path/name).read_bytes()).decode()
        self.deliver(dict(**claim,index=0,png=encoded("poster.png"),hash=sha256(path/"poster.png"),
                          compare=None if guided else encoded("compare.mp4"),ltx=encoded("ltx.mp4"),
                          receipt=json.loads((path/"result.json").read_bytes())))

    def transform(self,j,claim,halted):
        jobs=j["edits"]
        keys=[f"edit{i}" for i in range(len(jobs))]
        require(self.edits and self.state=="standby" and 1<=len(keys)<=EDIT_LIMIT and list(jobs)==keys)
        require(set(j["inputs"]) in ({"source"},{"source","reference"}))
        for i,key in enumerate(keys):
            cell=jobs[key]
            refs=cell["references"]
            require(refs[0]=="source.png" or (i>0 and refs[0]==keys[i-1]+".png"))
            require(refs[1:]==(["reference.png"] if "reference" in j["inputs"] else []))
            require(type(cell["seed"])==int and 0<=cell["seed"]<2**32 and
                    isinstance(cell["caption"],str) and 1<=len(cell["caption"])<=1200)
        path=self.edits/"series"/claim["attempt"]
        out=path/"work"
        path.mkdir(parents=True,mode=0o700)
        out.mkdir()
        for name,data in j["inputs"].items():
            raw=base64.b64decode(data["png"],validate=True)
            require(digest(raw)==data["hash"])
            (out/(name+".png")).write_bytes(raw)
        if "design" in j:
            require(len(keys)==1 and self.design_python.is_file() and self.design.is_file())
            require(shutil.disk_usage(path).free>200*1024**3)
            if j.get("selection"):
                mask=base64.b64decode(j["selection"],validate=True)
                require(digest(mask)==j["design"]["selection"])
                (out/"selection.png").write_bytes(mask)
            else:
                require(not j["design"].get("selection"))
        save_json(path/"jobs.json",jobs)
        save_json(path/"lease.json",claim)
        for name in ("guard.py","venv","weights","versions.txt","verified.txt"):
            (path/name).symlink_to(self.edits/name)
        (path/"render.py").symlink_to(self.edits/"hosted-render.py")
        # Run the operator's guarded transient unit inside this private batch.
        launch=(self.edits/"launch.sh").read_text().splitlines()
        (path/"launch.sh").write_text("\n".join(line for line in launch if not line.startswith("cd "))+"\n")
        if halted.is_set():
            return
        subprocess.run(["bash","launch.sh",*keys],cwd=path,check=True,timeout=30)
        try:
            for i,key in enumerate(keys):
                receipt=out/(key+".json")
                while not receipt.exists():
                    if halted.is_set():
                        return
                    unit=subprocess.run(["systemctl","--user","show","ideo46.service",
                                         "-p","WorkingDirectory","--value"],capture_output=True,text=True,timeout=10)
                    if unit.stdout.strip()!=str(path) and not receipt.exists():
                        if i == 0 and self.retry_deferred(path,claim,halted):
                            subprocess.run(["bash","launch.sh",*keys],cwd=path,check=True,timeout=30)
                            continue
                        if halted.is_set():
                            return
                        raise RuntimeError("Guarded batch ended early")
                    time.sleep(2)
                raw=(out/(key+".png")).read_bytes()
                record=json.loads(receipt.read_bytes())
                if "design" in j:
                    require(record["sha256"]==digest(raw))
                    subprocess.run([self.design_python,"-I",self.design],cwd=out,timeout=60,check=True,
                                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                                   env={"HOME":str(path),"PATH":"/usr/bin:/bin","TMPDIR":str(path)})
                    raw=(out/"result.png").read_bytes()
                    record["design"]=json.loads((out/"version.json").read_bytes())
                    record["proposalHash"]=record["sha256"]
                    record["sha256"]=digest(raw)
                self.deliver(dict(**claim,index=i,hash=digest(raw),png=base64.b64encode(raw).decode(),
                                  receipt=record))
        finally:
            (path/"STOP").touch()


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
