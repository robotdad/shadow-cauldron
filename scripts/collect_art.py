"""Explicit Curiosities transfers for known studio assets and personal libraries."""
import base64
import io
import re
import socket
import threading
import uuid
from datetime import datetime, timezone
from PIL import Image, ImageOps
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlencode

from storage import absolute
from sweep import sha256

PROJECT = "Shadow Cauldron"


def destination(cfg):
    if not cfg.get("curiosities"):
        raise ValueError("Choose an existing Curiosities library in shadow.local.json.")
    root = absolute(cfg["curiosities"])
    if not (root / "library.sqlite3").is_file():
        raise ValueError("Curiosities library unavailable. Check the folder mapping and retry.")
    cli = str(absolute(cfg["curiosities_cli"])) if cfg.get("curiosities_cli") else shutil.which("curiosities")
    if not cli or not Path(cli).is_file():
        raise ValueError("Install Curiosities or set curiosities_cli in shadow.local.json.")
    return cli, root


def invoke(cli, root, command, payload):
    try:
        result = subprocess.run([cli, command, "-", "--library", str(root)],
            input=json.dumps(payload), capture_output=True, encoding="utf-8",
            env=dict(os.environ, PYTHONUTF8="1"), timeout=150,
            creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Curiosities timed out. Retry the unchanged save to check its receipt.") from exc
    if result.returncode:
        raise ValueError("Curiosities could not confirm the save. Check the library and retry.")
    return json.loads(result.stdout)


def make_note(image, jobs, files, page):
    chain = []
    current = image
    seen = set()
    while current:
        key = current["k"]
        if current["file"] in seen:
            raise ValueError("Circular ancestry")
        seen.add(current["file"])
        step=current.get("editStep",{})
        job = jobs.get(key, {})
        mode = job.get("mode") or ("replay" if job else "study")
        line = f"{key} / {Path(current['file']).name} · {mode} · {current['model']}"
        if current.get("printLayers"):
            line += "\nPrint layers, bottom to top " + json.dumps(current["printLayers"],sort_keys=True)
        if current.get("construction"):
            line += "\nConstruction " + json.dumps(current["construction"], sort_keys=True)
        if current.get("printSettings"):
            line += "\nPigment and geometry " + json.dumps(current["printSettings"], ensure_ascii=False, sort_keys=True)
        elif current.get("plate"):
            line += "\nGeometry " + json.dumps(current["plate"], sort_keys=True)
        if job.get("mode")=="import":
            if job["story"].get("reference"):
                line += "\nCuriosities " + json.dumps(job["story"]["reference"],ensure_ascii=False)
            else:
                line += "\nReference edit prompt " + step.get("instruction",job["story"]["editPrompt"])
        elif not current.get("printSettings") and current.get("prompt"):
            line += "\nPrompt " + current["prompt"]
        if current.get("negative"):
            line += "\nNegative prompt " + current["negative"]
        line += "\nSettings " + json.dumps(current["params"], ensure_ascii=False, sort_keys=True)
        line += "\nSHA-256 " + current["hash"]
        chain.append(line)
        if not job.get("parent"):
            break
        current = files.get(step.get("source",job["parent"]))
        if not current or current["hash"] != step.get("sourceHash",job["parentHash"]):
            raise ValueError("Incomplete ancestry. Check the field library.")
    link = page + "?" + urlencode(dict(run=image["k"], image=image["file"]))
    return "Shadow Cauldron · technique and ancestry\n" + link + "\n\n" + "\n\n".join(reversed(chain))


def save(cfg, store, image, technique, collection, observation):
    cli, root = destination(cfg)
    path = store.media(image["file"])
    if sha256(path) != image["hash"]:
        raise ValueError("The original has changed. Nothing collected.")
    if not isinstance(collection,str) or not 1 <= len(collection.strip()) <= 100:
        raise ValueError("Choose a collection name up to 100 characters.")
    if not isinstance(observation,str) or len(observation)>4000:
        raise ValueError("Use up to 4000 characters for the observation.")
    note = ("Artist observation\n" + observation.strip() + "\n\n" if observation.strip() else "") + technique
    source = dict(location=str(path), title=f"{image['k']} · {path.stem}",
                  context=dict(field=image["k"],sha256=image["hash"]))
    payload = dict(source=source, project=PROJECT, collection=collection.strip(), note=note)
    payload["request_id"] = hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
    payload["retry_partial"] = True
    receipt = invoke(cli,root,"collect",payload)
    ref = receipt["reference_id"]
    if receipt["status"] != "complete":
        return dict(status="partial",reference=ref)
    # Confirm the retained bytes and project annotation before reporting success.
    data = invoke(cli,root,"manage",dict(action="get",reference_id=ref,project=PROJECT))
    record = data["reference"]
    retained = any(a["role"]=="original" and a["sha256"]==image["hash"]
                   and a["id"] not in data["missing_assets"]
                   and sha256(Path(data["assets"][a["id"]]))==image["hash"] for a in record["assets"])
    annotated = any(a["text"]==note for a in data["annotations"])
    if not (retained and annotated and record["retained"] and collection.strip() in record["collections"]):
        raise ValueError("Could not verify the original, collection and technique note. Check Curiosities.")
    return dict(status="complete",reference=ref,collection=collection.strip(),sha256=image["hash"])


# Hosted libraries are served by one private, networkless bridge per studio owner.
PREFERENCES = dict(collection=PROJECT, motion="ltx", target="auto", count=4, steps=24,
                   guidance=6, sampler="euler", library=None)
SETTINGS_LOCK = threading.RLock()
SOCKETS = Path("/run/shadow-cauldron/libraries")


def _profile(store, sc):
    if sc.provider!="host" or sc.shared or sc.readonly or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,47}",sc.user):
        raise ValueError("Open your personal studio to manage settings.")
    return store.local/"preferences"/(hashlib.sha256(sc.area.encode()).hexdigest()+".json")


def preferences(store, sc):
    path=_profile(store,sc)
    return {**PREFERENCES,**(json.loads(path.read_text("utf8")) if path.is_file() else {})}


def bridge(sc,action,**data):
    path=SOCKETS/sc.user/"library.sock"
    try:
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as sock:
            sock.settimeout(45)
            sock.connect(str(path))
            sock.sendall(json.dumps(dict(action=action,**data)).encode()+b"\n")
            with sock.makefile("rb") as stream:
                result=json.loads(stream.readline(18*1024*1024))
    except (AttributeError,OSError,ValueError) as exc:
        raise ValueError("Personal library unavailable. Ask the studio administrator to check the home connection.") from exc
    if result.get("error"):
        raise ValueError(result["error"])
    return result


def label(value,limit=100,empty=False):
    if not isinstance(value,str) or len(value)>limit or not empty and not value.strip():
        raise ValueError(f"Use up to {limit} characters.")
    return value.strip()


def settings(store,sc,d,workers):
    action=d.get("action")
    if action in ("connect","test"):
        _profile(store,sc)
        info=bridge(sc,"info")
    with SETTINGS_LOCK:
        cfg=preferences(store,sc)
        if action=="read":
            return cfg
        if action=="disconnect":
            cfg["library"]=None
        elif action in ("connect","test"):
            if action=="test":
                if not cfg["library"] or cfg["library"]!=info["library"]:
                    raise ValueError("Connect your home library first.")
                return info
            cfg["library"]=info["library"]
        elif action=="collection":
            cfg["collection"]=label(d["collection"])
        elif action=="preferences":
            from field_spec import SAMPLERS
            if (d["target"] not in ["auto",*workers] or d["motion"] not in ("ltx","h3")
                    or d["sampler"] not in SAMPLERS or type(d["count"])!=int or d["count"] not in (1,4,8,16,32)
                    or type(d["steps"])!=int or not 1<=d["steps"]<=300
                    or type(d["guidance"]) not in (int,float) or not 0<=d["guidance"]<=20):
                raise ValueError("Check the model, worker and generation settings.")
            for k in ("target","motion","sampler","count","steps","guidance"):
                cfg[k]=d[k]
        else:
            raise ValueError("Unknown settings action.")
        path=_profile(store,sc)
        path.parent.mkdir(exist_ok=True,parents=True)
        tmp=path.with_suffix(".tmp")
        tmp.write_text(json.dumps(cfg),encoding="utf8")
        tmp.replace(path)
        return cfg


def library_request(app,sc,d):
    cfg=preferences(app.STORE,sc)
    library=cfg["library"]
    if not library:
        raise ValueError("Open Settings → Curiosities to connect your home library.")
    action=d["action"]
    if action=="browse":
        offset=d.get("offset",0)
        if type(offset)!=int or offset<0:
            raise ValueError("Invalid result page.")
        return bridge(sc,action,library=library,offset=offset,
                      query=label(d.get("query",""),200,True),collection=label(d.get("collection",""),100,True))
    if action not in ("import","thumbnail"):
        raise ValueError("Unknown library action.")
    selection={k:label(d[k],128) for k in ("reference","asset","sha256")}
    response=bridge(sc,action,library=library,**selection)
    if action=="thumbnail":
        return response
    raw=base64.b64decode(response["image"],validate=True)
    if hashlib.sha256(raw).hexdigest()!=selection["sha256"]:
        raise ValueError("The selected revision changed. Refresh your library.")
    observation=label(d.get("observation",""),4000,True)
    role=d.get("role","source")
    if role not in ("source","palette","guide"):
        raise ValueError("Choose a reference role.")
    with Image.open(io.BytesIO(raw)) as original:
        if max(original.size)>4096 or getattr(original,"is_animated",False):
            raise ValueError("Choose a still up to 4096 pixels per side.")
        art=ImageOps.exif_transpose(original).convert("RGBA" if "A" in original.getbands() else "RGB")
        art.info.clear()
    key="field-"+uuid.uuid4().hex[:12]
    created=datetime.now(timezone.utc).isoformat()
    title=response["title"]
    story=dict(title=title,provider="Curiosities",date=created[:10],request=observation or title,
               decision="Selected as "+role,editPrompt="",branchPrompt=title,
               reference=dict(**selection,library=library,role=role,observation=observation,
                              libraryObservation=response.get("observation","")))
    with app.LOCK:
        folder=app.STORE.create(key)
        for dirname in ("images","metadata"):
            (folder/dirname).mkdir()
        path=folder/"images/000.png"
        art.save(path)
        base="../runs/fields/"+key
        item=dict(k=key,file=base+"/images/000.png",thumb=base+"/images/000.jpg",
                  meta=base+"/metadata/000.json",hash=sha256(path),model="Curiosities",prompt=title,
                  imported=True,params=dict(width=art.width,height=art.height),
                  branchDefaults=dict(seed=0,steps=24,cfg=6,sampler_name="euler",scheduler="normal"))
        art.thumbnail((320,320))
        art.convert("RGB").save(path.with_suffix(".jpg"),quality=92)
        job=dict(**sc.stamp(),id=key,mode="import",axis="edit",values=[title],rowAxis=None,
                 rowValues=[],parent=None,parentHash=None,parentRun=None,created=created,story=story,
                 displayName=title,status="complete",images=[item])
        app.save_json(folder/"metadata/000.json",dict(asset=item,story=story))
        app.persist(job)
        app.remember(job)
    return dict(id=key,url=app.page_url()+"?"+urlencode(dict(run=key,image=item["file"])))


def hosted_save(sc,cfg,store,image,technique,collection,observation):
    if not cfg.get("library"):
        raise ValueError("Connect your personal library in Settings.")
    observation=label(observation,4000,True)
    path=store.media(image["file"])
    if path.stat().st_size>12*1024*1024 or sha256(path)!=image["hash"]:
        raise ValueError("Choose an unchanged original up to 12 MiB.")
    note=("Artist observation\n"+observation+"\n\n" if observation else "")+technique
    return bridge(sc,"collect",library=cfg["library"],collection=label(collection),note=note,
                  title=image["k"]+" · "+path.stem,sha256=image["hash"],
                  image=base64.b64encode(path.read_bytes()).decode())
