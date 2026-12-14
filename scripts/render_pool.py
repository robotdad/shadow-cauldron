"""Hosted, pull-only SDXL coordinator. No ComfyUI access or remote shell."""
import base64
import hashlib
import hmac
import io
import json
import math
import re
import secrets
import time

from PIL import Image
import field_queue as queue
from field_spec import MODEL, cells
from sweep import save_json

DIGEST = "e6bb9ea85bbf7bf6478a7c6d18b71246f22e95d41bcdd80ed40aa212c33cfeff"
TTL = 120
NAME = re.compile(r"[a-z][a-z0-9-]{0,31}")
MODES = {"prompt", "seed", "evolve", "compose", "replay"}


def require(ok):
    if not ok:
        raise ValueError("Invalid worker request")


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Pool:
    def __init__(self, app, config):
        self.app = app
        self.store = app.STORE
        self.config = config
        self.workers = {}
        self.samples = {}
        for name, key in config.items():
            require(NAME.fullmatch(name) and name != "auto" and re.fullmatch("[a-f0-9]{64}", key))
        require(len(set(config.values())) == len(config))

    def authorize(self, name, token):
        return bool(name in self.config and token and
                    hmac.compare_digest(self.config[name], digest(token.encode())))

    def jobs(self):
        return [j for j in self.app.JOBS.values() if j.get("_attempt") and
                j["status"] in ("running","stopping")]

    def expire(self):
        for j in self.jobs():
            if j["_until"] < time.time():
                j.update(status="interrupted", error="Worker lost. Inspect its receipts before retrying.")
                queue.persist(self.store,j)

    def status(self, detailed=False):
        with self.app.LOCK:
            self.expire()
            result = []
            for name in self.config:
                w = self.workers.get(name, {})
                job = next((j for j in self.jobs() if j["worker"]==name), None)
                online = time.time()-w.get("seen",0) < 35
                state = "offline" if not online else "rendering" if job else w["state"]
                row = dict(name=name, state=state)
                if detailed:
                    row.update(seen=w.get("seen"), model=MODEL if w.get("digest")==DIGEST else None,
                               geometry=w.get("lab",False), seconds=self.samples.get(name),
                               queue=w.get("depth"), job=job["id"] if job else None)
                result.append(row)
            return dict(configured=bool(self.config), online=any(w["state"] in
                        ("ready","rendering","standby") for w in result), workers=result)

    def pick(self,j):
        need_lab = j["mode"]=="seed" or (j["mode"]=="replay" and j.get("requiresLab"))
        busy = {row["worker"] for row in self.jobs()}
        eligible = [(self.samples.get(n,20) + (45 if w["state"]=="standby" else 0),n)
                    for n,w in self.workers.items() if n not in busy
                    and j.get("target","auto") in ("auto",n) and time.time()-w["seen"] < 35
                    and w["state"] in ("ready","standby") and not w["depth"]
                    and w["digest"]==DIGEST and (not need_lab or w["lab"])]
        return min(eligible)[1] if eligible else None

    def poll(self,name,d):
        require(d.get("protocol")==1 and d["state"] in ("ready","busy","standby","unavailable"))
        require(type(d["depth"])==int and d["depth"]>=0)
        self.workers[name] = dict(seen=time.time(),state=d["state"] if d["digest"]==DIGEST else "unavailable",
                                  depth=d["depth"],digest=d["digest"],lab=d.get("lab") is True)
        if d.get("attempt"):
            j=self.app.JOBS.get(d["id"])
            if not j or j.get("_attempt")!=d["attempt"] or j.get("worker")!=name:
                return {"status":"lost"}
            if j["status"] in ("running","stopping"):
                j["_until"]=time.time()+TTL
                queue.persist(self.store,j)
            return {"status":j["status"]}
        if any(j["worker"]==name for j in self.jobs()):
            return {}
        for j in sorted((row for row in self.app.JOBS.values() if row["status"]=="queued"
                         and row.get("mode") in MODES),key=lambda row:row["created"]):
            if self.pick(j)!=name:
                continue
            if d["state"]=="standby":
                return {"wake":True}
            path=self.store.folder(j["id"])
            recipe={key:j[key] for key in ("id","mode","values","axis","rowValues","rowAxis",
                    "prompt","negative","base","mix","plate","denoise","parentHash","geometry") if key in j}
            if j["mode"]=="compose":
                recipe["mask"]=json.loads((path/"inputs/paint.json").read_text(encoding="utf8"))
            if j["parent"]:
                x=self.app.FILES[j["parent"]]
                require(x["hash"]==j["parentHash"])
                raw=self.store.media(x["file"]).read_bytes()
                require(digest(raw)==x["hash"])
                recipe["source"]={k:x[k] for k in ("file","params","branchDefaults","hash","prompt",
                                    "imported","starter","snapshot","plate") if k in x}
                recipe["png"]=base64.b64encode(raw).decode()
            attempt=secrets.token_hex(24)
            j.update(worker=name,status="running",_attempt=attempt,_until=time.time()+TTL)
            queue.persist(self.store,j)
            queue.ticket(self.store,j).unlink(missing_ok=True)
            return dict(recipe=recipe,attempt=attempt)
        return {}

    def upload(self,j,d):
        i=d["index"]
        require(type(i)==int and 0<=i<=len(j["images"]))
        if i<len(j["images"]):
            require(j["images"][i]["hash"]==d["hash"])
            return {"accepted":i}
        require(j["status"] in ("running","stopping"))
        changes=list(cells(j))
        require(i<len(changes))
        raw=base64.b64decode(d["png"],validate=True)
        require(digest(raw)==d["hash"])
        with Image.open(io.BytesIO(raw)) as img:
            require(img.format=="PNG" and img.size==(768,768))
            img.load()
            data=json.loads(img.info["experiment"])
            thumb=img.convert("RGB")
        ctx=data["context"]
        require(ctx["study"]==j["id"] and ctx["changes"]==changes[i] and
                ctx["parent_sha256"]==j["parentHash"] and data["runtime"]["checkpoint_sha256"]==DIGEST)
        seconds=float(d["seconds"])
        require(math.isfinite(seconds) and 0<=seconds<86400)
        receipt=d["receipt"]
        require(isinstance(receipt,str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,128}",receipt))
        path=self.store.folder(j["id"])
        root=f"../runs/fields/{j['id']}"
        idx=f"{i:03d}"
        aux=None
        if d.get("noise"):
            noise=base64.b64decode(d["noise"],validate=True)
            with Image.open(io.BytesIO(noise)) as im:
                require(im.format=="PNG" and max(im.size)<=1024)
                im.verify()
            (path/f"noise/{idx}.png").write_bytes(noise)
            aux=f"{root}/noise/{idx}.png"
        for key,label in (("source","source"),("mask","mask"),("plate","geometry")):
            if key+"_png_base64" in ctx:
                file=f"inputs/{label}-{idx}.png"
                payload=base64.b64decode(ctx[key+"_png_base64"],validate=True)
                with Image.open(io.BytesIO(payload)) as im:
                    require(im.format=="PNG" and max(im.size)<=1024)
                    im.verify()
                (path/file).write_bytes(payload)
                if key=="mask":
                    aux=root+"/"+file
        (path/f"images/{idx}.png").write_bytes(raw)
        thumb.thumbnail((320,320))
        thumb.save(path/f"images/{idx}.jpg",quality=90)
        meta=f"metadata/{idx}.json"
        save_json(path/meta,dict(context={k:v for k,v in ctx.items() if not k.endswith("_base64")},
                    runtime=data["runtime"], generation_graph=data["generation_graph"],
                    worker=j["worker"],prompt_id=receipt,seconds=seconds,sha256=d["hash"]))
        parent=self.app.FILES.get(j["parent"],{})
        x=dict(k=j["id"],params=ctx["parameters"],prompt=j.get("prompt",parent.get("prompt","")),
               model=MODEL,file=f"{root}/images/{idx}.png",thumb=f"{root}/images/{idx}.jpg",
               meta=root+"/"+meta,hash=d["hash"],aux=aux,worker=j["worker"])
        if ctx.get("plate"):
            x["plate"]=ctx["plate"]
        self.app.remember(queue.record(self.store,j["id"],image=x))
        self.samples[j["worker"]]=round(.7*self.samples.get(j["worker"],seconds)+.3*seconds,2)
        return {"accepted":i}

    def handle(self,name,d):
        with self.app.LOCK:
            self.expire()
            if d["op"]=="poll":
                return self.poll(name,d)
            j=self.app.JOBS[d["id"]]
            require(j.get("worker")==name and j.get("_attempt")==d["attempt"])
            if d["op"]=="image":
                return self.upload(j,d)
            require(d["op"] in ("finish","fail"))
            if j["status"] in ("running","stopping"):
                if d["op"]=="finish":
                    require(j["status"]=="stopping" or len(j["images"])==len(list(cells(j))))
                self.app.remember(queue.record(self.store,j["id"],finish=True,
                    error="Worker failed. Inspect worker receipts." if d["op"]=="fail" else None))
            return {"status":self.app.JOBS[j["id"]]["status"]}
