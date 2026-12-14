"""Loopback-only server for recorded and nested SDXL fields."""
import base64
import copy
import json
import os
import subprocess
import threading
import traceback
import time
from types import SimpleNamespace
import uuid
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

from PIL import Image
import round_two as lab
import composition as comp
import geometry
import printroom
import collect_art
import sharing
import studios
from studios import current
from storage import STORE, CONFIGURATION
from sweep import graph as text_graph
from sweep import ROOT, RUNTIME, FORGE, api, save_json, sha256

HOME = ROOT / "field-guide"
HOST = "127.0.0.1:8191"
URL = "/diffusion-experiments/field-guide/field.html"
LOCK = threading.RLock()
READY = threading.Condition(LOCK)
JOBS = {}
FILES = {}
SAMPLERS = ["euler", "euler_ancestral", "heun", "dpmpp_2m", "dpm_2", "dpmpp_sde", "lms", "ddim"]
CHOICES = {"sampler_name": SAMPLERS, "scheduler": ["normal", "karras", "exponential", "simple"]}
RANGES = {"steps": (1, 300), "seed": (0, 2**53-1), "cfg": (0, 20),
          "mix": (0, 1), "threshold": (0, 100), "denoise": (0.01, 1)}
RANGES.update(comp.GEO)
PLATE_AXES={"plateDepth":"depth","platePhase":"phase","plateWeight":"weight","plateRatio":"ratio"}
RANGES.update({k:geometry.LIMITS[v] for k,v in PLATE_AXES.items() if v!="ratio"})
CHOICES["plateRatio"]=["1:1","2:1","3:2","4:3","5:4","5:3","7:4","8:5","9:8","7:5","9:5","11:6","11:8","13:8","13:9","15:8"]
ACTIVE = {"queued", "running", "stopping"}


def persist(j):
    path = STORE.folder(j["id"]) / "field.json"
    temp = path.with_suffix(".tmp")
    save_json(temp, j)
    os.replace(temp, path)


def load():
    STORE.local.mkdir(parents=True, exist_ok=True)
    catalog = json.loads((HOME / "catalog.js").read_text(encoding="utf-8").removeprefix("const studies="))
    for k, rows in catalog.items():
        if isinstance(rows, list):
            for x in rows:
                FILES[x["file"]] = dict(x, k=k)
    for path in STORE.manifests():
        j = json.loads(path.read_text(encoding="utf-8"))
        if j["id"] != path.parent.name:
            raise ValueError("Field manifest and directory disagree")
        # Only unclaimed fields from the serial scheduler are safe to resume.
        if j["status"] in ACTIVE and not (j["status"]=="queued" and j.get("queueVersion")==1 and not j["images"]):
            j.update(status="interrupted", error="Check Comfy history and saved receipts before retrying.")
            persist(j)
        JOBS[j["id"]] = j
        for x in j["images"]:
            FILES[x["file"]] = x


def visible(run):
    if run in JOBS:
        return current.get().sees(JOBS[run])
    if run and run.startswith("field-"):
        return False
    if run=="seedplates":
        return current.get().area!="owner"
    return current.get().area=="owner"


def image_for(ref):
    x=FILES.get(ref)
    return x if x and visible(x["k"]) else None


def page_url():
    sc=current.get()
    return "http://"+sc.host+sc.prefix+URL


def publish(d):
    if current.get().shared:
        raise ValueError("Choose a personal field.")
    with LOCK:
        if "file" in d:
            x=image_for(d["file"])
            if not x or x["hash"]!=d.get("hash"):
                raise ValueError("Select an image.")
            rows=[x]
        else:
            k=d["run"]
            if not visible(k) or JOBS.get(k,{}).get("status") in ACTIVE:
                raise ValueError("Choose a finished field.")
            rows=[x for x in FILES.values() if x["k"]==k]
            if not rows or d["count"]!=len(rows):
                raise ValueError("Reopen the field and check the image count.")
    job=sharing.snapshot(STORE,rows,d.get("prompt",""))
    with LOCK:
        persist(job)
        JOBS[job["id"]]=job
        FILES.update({x["file"]:x for x in job["images"]})
    return dict(id=job["id"],count=len(rows))


def resolve(url):
    u = urlsplit(url)
    sc=current.get()
    if u.netloc!=sc.host or u.path.startswith("/shared/")!=sc.shared:
        raise ValueError("Open the link in the correct studio.")
    u=u._replace(netloc=HOST,path=u.path.removeprefix(sc.prefix))
    if u.scheme=="http" and u.netloc==HOST and u.path==URL.replace("field.html","studio.html"):
        from urllib.parse import urlencode
        recipe=json.loads(parse_qs(u.query)["recipe"][0])
        recipe["settings"]=printroom.validate(recipe["settings"])
        ref=resolve(page_url()+"?"+urlencode({"image":recipe["image"]})) if recipe.get("image") else {}
        return dict(ref,incantation=recipe)
    if u.scheme=="http" and u.netloc==HOST and u.path==URL.replace("field.html","print.html"):
        from urllib.parse import urlencode
        q=parse_qs(u.query)
        ref=resolve(page_url()+"?"+urlencode({"image":q["image"][0]}))
        ref["printSettings"]=printroom.validate(json.loads(q["settings"][0])) if "settings" in q else None
        return ref
    if u.scheme=="http" and u.netloc==HOST and u.path==URL.replace("field.html","geometry.html"):
        q=parse_qs(u.query)
        return {"plate":geometry.recipe(json.loads(q["plate"][0])) if "plate" in q else None,
                "field":{k:v[0] for k,v in q.items() if k!="plate"}}
    if u.scheme != "http" or u.netloc != HOST or u.path != URL:
        raise ValueError("Expected a local field URL.")
    q = parse_qs(u.query)
    run = q.get("run", [""])[0]
    file = q.get("image", [""])[0]
    if run and not visible(run):
        raise ValueError("Unknown field.")
    if file:
        x = image_for(file)
        if not x or (run and x["k"] != run):
            raise ValueError("Unknown image in this field.")
        run = x["k"]
    if "draft" in q:
        draft_id=q["draft"][0]
        if len(draft_id)!=32 or any(c not in "0123456789abcdef" for c in draft_id):
            raise ValueError("Invalid draft ID.")
        path=STORE.local/"drafts"/(draft_id+".json")
        if not path.is_file():
            raise ValueError("Unknown draft.")
        draft=json.loads(path.read_text(encoding="utf-8"))
        if not current.get().owns(draft) or not file or draft["file"]!=file or draft["hash"]!=FILES[file]["hash"]:
            raise ValueError("This draft belongs to another parent.")
    else:
        draft=None
    rows = [x for x in FILES.values() if x["k"] == run]
    if run not in JOBS and not rows:
        raise ValueError("Open a specific field or image first.")
    chain = []
    k = run
    while k in JOBS:
        j = JOBS[k]
        chain.append({key:v for key,v in j.items() if key!="images"})
        k = j["parentRun"]
    return dict(run=run, draft=draft, image=FILES.get(file), images=[] if file else rows, lineage=chain[::-1])


def normalize(d):
    if not isinstance(d,dict):
        raise ValueError("Expected a field request.")
    d=dict(d)
    if "url" in d:
        ref=resolve(d.pop("url"))
        x=ref.get("image")
        if ref.get("draft"):
            d={**{k:v for k,v in ref["draft"].items() if k not in ("studio","author")},**d}
        if not x:
            raise ValueError("Choose one image from the resolved field.")
        d.update(file=x["file"],hash=x["hash"])
    if "reuseMask" in d:
        ref=d.pop("reuseMask")
        if ref not in JOBS or not visible(ref) or JOBS[ref].get("mode")!="compose":
            raise ValueError("Choose a Compose field ID.")
        d["mask"]=json.loads((STORE.folder(ref)/"inputs/paint.json").read_text(encoding="utf-8"))
    allowed_keys={"file","hash","mode","prompt","denoise","mask","plate","mix","axis","values","rowAxis","rowValues"}
    if d.get("mode")=="prompt":
        allowed_keys={"mode","prompt","negative","base","axis","values","rowAxis","rowValues"}
    if set(d)-allowed_keys:
        raise ValueError("Unexpected field options.")
    return d


def prompt_source(d):
    if "file" in d or "hash" in d or "denoise" in d:
        raise ValueError("A prompt field starts without a parent or denoise setting.")
    base=dict(seed=0,steps=24,cfg=6,sampler_name="euler",scheduler="normal")
    overrides=d.get("base",{})
    if not isinstance(overrides,dict) or overrides.keys()-base.keys():
        raise ValueError("Unknown prompt settings.")
    base.update(overrides)
    for name,value in base.items():
        if name in CHOICES:
            if value not in CHOICES[name]:
                raise ValueError("Unknown "+name)
        else:
            lo,hi=RANGES[name]
            if type(value) not in (int,float) or not lo<=value<=hi or (name!="cfg" and type(value)!=int):
                raise ValueError("Invalid "+name)
    negative=d.get("negative","")
    if not isinstance(negative,str) or len(negative)>4000:
        raise ValueError("Use a negative prompt of at most 4000 characters.")
    return dict(file=None,k=None,hash=None,params=base,model=lab.MODEL,prompt=d.get("prompt",""),negative=negative)


def validate(d):
    if not isinstance(d, dict):
        raise ValueError("Invalid request")
    x = prompt_source(d) if d.get("mode")=="prompt" else image_for(d.get("file"))
    if not x or x["hash"] != d.get("hash"):
        raise ValueError("Choose an original from this catalog.")
    axis, values = d.get("axis"), d.get("values")
    mode = d.get("mode","replay")
    if x.get("imported") and mode=="replay":
        raise ValueError("This reference edit has no ComfyUI graph. Use Evolve or Compose.")
    available = set(x["params"])-set(comp.GEO)-set(PLATE_AXES) if mode=="replay" else set(comp.BASE)
    if mode=="prompt":
        available=set(x["params"])
    if mode=="seed":
        available=(set(comp.BASE)-{"denoise"})|{"mix"}
    if mode=="compose":
        available.update(comp.GEO)
    if mode=="seed" or (mode=="compose" and isinstance(d.get("mask"),dict) and "plate" in d["mask"]):
        available.update(PLATE_AXES)
    if axis not in available or axis not in (CHOICES | RANGES):
        raise ValueError("Axis unavailable for this workflow.")
    if not isinstance(values, list) or not 1 <= len(values) <= 256:
        raise ValueError("Choose 1-256 values.")
    for v in values:
        if axis in CHOICES:
            if v not in CHOICES[axis]:
                raise ValueError("Unknown method.")
        else:
            lo, hi = RANGES[axis]
            if (type(v) not in (float, int) or not lo <= v <= hi or
                    (axis in ("steps", "seed", "copies", "plateDepth") and type(v) is not int)):
                raise ValueError(f"Invalid {axis}. Use {lo}-{hi}.")
    if len(set(values)) != len(values):
        raise ValueError("Use distinct values.")
    return x, axis, values


def spec(d):
    x, axis, values = validate(d)
    row = d.get("rowAxis")
    rows = []
    if row is not None:
        if row == axis:
            raise ValueError("Choose different parameters for rows and columns.")
        _, _, rows = validate(dict(d, axis=row, values=d.get("rowValues")))
        if max(len(values), len(rows)) > 32:
            raise ValueError("A two-axis field supports up to 32 rows and 32 columns.")
    mode=d.get("mode","replay")
    if mode not in ("replay","evolve","compose","seed","prompt"):
        raise ValueError("Unknown branch mode.")
    axes=dict(mode=mode,axis=axis,values=values,rowAxis=row,rowValues=rows)
    if mode=="seed":
        axes.update(plate=geometry.recipe(d.get("plate")),mix=comp.number(d.get("mix",.15),0,1,"mix"))
        if "denoise" in d:
            raise ValueError("Seed uses an empty latent, without denoise.")
    elif "plate" in d or "mix" in d:
        raise ValueError("Starting plate and mix require seed mode.")
    if mode!="replay":
        prompt=d.get("prompt",x["prompt"])
        if not isinstance(prompt,str) or not 1<=len(prompt.strip())<=4000:
            raise ValueError("Supply a prompt of up to 4000 characters.")
        axes["prompt"]=prompt
        if mode=="prompt":
            axes.update(base=x["params"],negative=x["negative"])
        elif mode!="seed":
            axes["denoise"]=comp.number(d.get("denoise",.55),.01,1,"denoise")
    elif "prompt" in d or "denoise" in d:
        raise ValueError("Replay uses the original prompt and graph.")
    if mode=="compose":
        axes["geometry"]=comp.validate_mask(d.get("mask"))
        comp.paint(d["mask"],axes["geometry"])
    elif "mask" in d:
        raise ValueError("Only Compose accepts a mask.")
    return x,axes


def cells(j):
    for row in j.get("rowValues") or [None]:
        for v in j["values"]:
            changes = {j["axis"]:v}
            if row is not None:
                changes[j["rowAxis"]] = row
            yield changes


def start(d):
    with LOCK:
        d = normalize(d)
        x, axes = spec(d)
        if not (RUNTIME / "main.py").is_file() or not (FORGE / lab.MODEL).is_file():
            raise ValueError("Local SDXL needs ComfyUI and its checkpoint. See AGENTS.md. Geometry and Print room work on CPU.")
        key = "field-" + uuid.uuid4().hex[:12]
        path = STORE.create(key)
        for sub in ("images", "noise", "graphs", "metadata", "inputs"):
            (path / sub).mkdir()
        if axes["mode"]=="compose":
            save_json(path/"inputs/paint.json", d["mask"])
        j = dict(**current.get().stamp(),id=key, parent=x["file"], parentRun=x["k"], parentHash=x["hash"],
                 **axes, created=datetime.now(timezone.utc).isoformat(),
                 status="queued", queueVersion=1, images=[])
        chain=[]
        ancestor=x["k"]
        while ancestor in JOBS:
            previous=JOBS[ancestor]
            if previous.get("mode")=="import":
                edit=previous["images"][0]
                chain.append(dict(field=ancestor,model=edit["model"],hash=edit["hash"],
                    parent=previous["parent"],parentHash=previous["parentHash"],story=previous["story"]))
            ancestor=previous["parentRun"]
        if chain:
            j["creativeHistory"]=chain[::-1]
        persist(j)
        JOBS[key] = j
        READY.notify()
        return key


def stop(j):
    with READY:
        if j["status"]=="queued":
            j.update(status="cancelled")
        elif j["status"]=="running":
            j.update(status="stopping")
        else:
            return
        persist(j)
        READY.notify()


def serve_queue():
    # A single consumer owns the worker. Mark the claim durably before any
    # submission, so interruption never replays a possibly submitted cell.
    while True:
        with READY:
            READY.wait_for(lambda:any(j["status"]=="queued" for j in JOBS.values()))
            j=min((j for j in JOBS.values() if j["status"]=="queued"),key=lambda j:j["created"])
            j.update(status="running")
            try:
                persist(j)
            except OSError:
                j.update(status="queued")
                READY.wait(timeout=10)
                continue
        try:
            work(j)
        except OSError:
            # If recording a failed job also failed, do not replay it or
            # lose the scheduler. The durable claim is already "running".
            traceback.print_exc()


def prepare(x):
    src = STORE.media(x["file"])
    if sha256(src) != x["hash"]:
        raise ValueError("Parent PNG has changed.")
    if x.get("starter") or x.get("snapshot"):
        runtime_info()
        return None, {}
    if x.get("imported"):
        # Only use the ancestor's runtime check. Never send its graph to the edit.
        parent = JOBS[x["k"]]
        origin = FILES[parent["parent"]]
        if origin["hash"] != parent["parentHash"]:
            raise ValueError("Edit ancestry mismatch")
        prepare(origin)
        return None, {}
    with Image.open(src) as img:
        data = json.loads(img.info["experiment"])
    graph = data["generation_graph"]
    if graph["1"]["inputs"]["ckpt_name"] != lab.MODEL:
        raise ValueError("Unexpected checkpoint.")
    for node in graph.values():
        if node["class_type"] not in {"CheckpointLoaderSimple","CLIPTextEncode","EmptyLatentImage",
                "KSampler","LabStudySampler","VAEDecode","SaveImage","VAEEncode","LoadImage",
                "ImageToMask","SetLatentNoiseMask","ImageCompositeMasked"}:
            raise ValueError("Unsupported workflow.")
    for node, key in (("8", "source_png_base64"), ("9", "mask_png_base64"), ("13","plate_png_base64")):
        if node in graph:
            source = RUNTIME / "input" / graph[node]["inputs"]["image"]
            if source.read_bytes() != base64.b64decode(data["context"][key]):
                raise ValueError("Original input differs from the retained image.")
    if runtime_info()["checkpoint_sha256"] != data["runtime"]["checkpoint_sha256"]:
        raise ValueError("Installed SDXL differs from the parent checkpoint.")
    return graph, data["context"]


def runtime_info():
    if not lab.RUNTIME_INFO:
        lab.RUNTIME_INFO = dict(model=lab.MODEL, checkpoint_sha256=sha256(FORGE/lab.MODEL),
            comfy_revision=subprocess.check_output(["git","-C",str(RUNTIME),"rev-parse","HEAD"],text=True).strip(),
            geometry_sha256=sha256(Path(geometry.__file__)),
            composition_sha256=sha256(Path(comp.__file__)),
            lab_node_sha256=sha256(ROOT/"scripts/lab_nodes.py"), runner_sha256=sha256(Path(__file__)),
            submit_sha256=sha256(Path(lab.__file__)), resolution=768)
    return lab.RUNTIME_INFO


def generate(j, x, graph, original, index, changes, mask=None):
    k, axis = j["id"], j["axis"]
    path = STORE.folder(k)
    variation={PLATE_AXES[k]:v for k,v in changes.items() if k in PLATE_AXES}
    if variation:
        plate={**x["plate"], **variation}
        if mask:
            mask=dict(mask,plate=plate)
            x=dict(x,plate=plate)
            original=dict(original,plate=plate)
        else:
            graph,original,x=comp.seed_graph(dict(j,plate=plate),x,path,index)
    workflow = copy.deepcopy(graph)
    workflow["5"]["inputs"].update({k:v for k,v in changes.items() if k not in comp.GEO and k not in PLATE_AXES})
    for node in ("7", "25"):
        if node in workflow:
            workflow[node]["inputs"]["filename_prefix"] = f"fields/{k}/{index:03d}-{node}"
    params = dict(x["params"])
    params.update(changes)
    if "sampler" in params:
        params["sampler"] = params["sampler_name"]
    ctx = {a:b for a,b in original.items() if a not in ("description","family","study","parameters")}
    ctx.update(study=k, parameters=params, parent=x["file"], parent_sha256=x["hash"], axis=axis, changes=changes)
    ctx["mode"]=j["mode"]
    if j.get("creativeHistory"):
        ctx["creativeHistory"]=j["creativeHistory"]
    if mask:
        x=dict(x,aux=comp.apply_mask(j,path,index,mask,params,workflow,ctx))
    target = lab.submit(path, index, workflow, ctx)
    rec = dict(context={a:b for a,b in ctx.items() if not a.endswith("_base64")},
               generation_graph=workflow, runtime=lab.RUNTIME_INFO)
    save_json(path/f"metadata/{index:03d}.json", rec)
    base = f"../runs/fields/{k}"
    aux = f"{base}/noise/{target.name}" if "25" in workflow else x.get("aux")
    with Image.open(target) as image:
        image.thumbnail((320,320))
        image.convert("RGB").save(path/f"images/{index:03d}.jpg", quality=90)
    return dict(x, k=k, params=params, thumb=f"{base}/images/{index:03d}.jpg", file=f"{base}/images/{target.name}", aux=aux,
                hash=sha256(target), meta=f"{base}/metadata/{index:03d}.json")


def fresh_graph(j,x):
    p=x["params"]
    args=SimpleNamespace(model=lab.MODEL,prompt=j["prompt"],size=768,scheduler=p["scheduler"])
    graph=text_graph(args,p["sampler_name"],p["steps"],p["cfg"],p["seed"],"field")
    graph["3"]["inputs"]["text"]=j["negative"]
    return graph,dict(prompt=j["prompt"],negative=j["negative"])


def work(j):
    try:
        if j["mode"]=="prompt":
            x=prompt_source(j)
            runtime_info()
            graph,ctx=fresh_graph(j,x)
        else:
            x=FILES[j["parent"]]
            if x["hash"]!=j["parentHash"]:
                raise ValueError("Queued source changed.")
            graph,ctx=prepare(x)
        if x.get("imported"):
            x=dict(file=x["file"],hash=x["hash"],model=lab.MODEL,
                   prompt=x["prompt"],params=x["branchDefaults"])
        mask=None
        if j["mode"]=="seed":
            graph,ctx,x=comp.seed_graph(j,x,STORE.folder(j["id"]))
        elif j["mode"] not in ("replay","prompt"):
            path=STORE.folder(j["id"])
            if j["mode"]=="compose":
                mask=json.loads((path/"inputs/paint.json").read_text(encoding="utf-8"))
            graph,ctx,x=comp.create(j,x,STORE.media(x["file"]),path,mask)
            x.pop("plate",None)
            if mask and "plate" in mask:
                ctx["plate"]=x["plate"]=geometry.recipe(mask["plate"])
        grid = list(cells(j))
        for i, v in enumerate(grid):
            while True:
                with LOCK:
                    if j["status"]=="stopping":
                        break
                q=api("queue")
                if not q["queue_running"] and not q["queue_pending"]:
                    break
                time.sleep(2)
            with LOCK:
                if j["status"]=="stopping":
                    break
            result = generate(j, x, graph, ctx, i, v, mask)
            with LOCK:
                j["images"].append(result)
                FILES[result["file"]] = result
                persist(j)
        with LOCK:
            j.update(status="complete" if len(j["images"]) == len(grid) else "stopped")
            persist(j)
    except Exception as exc:
        traceback.print_exc()
        with LOCK:
            j.update(status="failed", error=f"{type(exc).__name__}: {exc}. Check worker and receipts before retrying.")
            persist(j)


PRINT_LOCK = threading.BoundedSemaphore(3)


def print_request(data):
    from urllib.parse import urlencode
    action=data.get("action","preview")
    with LOCK:
        x=image_for(data["file"])
        if not x or x["hash"]!=data["hash"]:
            raise ValueError("Unknown source")
    path=STORE.media(x["file"])
    if sha256(path)!=x["hash"]:
        raise ValueError("Source has changed")
    settings=printroom.validate(data["settings"])
    receipt=dict(parent=x["file"],parentHash=x["hash"],version=1)
    with Image.open(path) as im:
        source=im.convert("RGB")
    if action in ("preview","thumb","download"):
        size=220 if action=="thumb" else 768
        result=printroom.render(source,settings,size)
        return printroom.encode(result,dict(receipt,settings=settings,size=size))
    if action not in ("save","field"):
        raise ValueError("Unknown action")
    axis="palette"
    row=None
    values=[settings["palette"]]
    rows=[]
    if action=="field":
        row=data["row"]
        if row not in ("opacity","blend","finish") or (settings["region"]=="plate" and row!="finish"):
            raise ValueError("Invalid print field")
        rows=printroom.AXES[row]
        values=list(printroom.PALETTES)
        if settings["palette"]=="Custom":
            values.append("Custom")
    key="field-"+uuid.uuid4().hex[:12]
    folder=STORE.create(key)
    for sub in ("images","metadata"):
        (folder/sub).mkdir(parents=True)
    j=dict(**current.get().stamp(),id=key,parentRun=x["k"],mode="print",axis=axis,values=values,rowAxis=row,rowValues=rows,
           created=datetime.now(timezone.utc).isoformat(),status="complete",images=[],**receipt)
    defaults=x.get("branchDefaults",x["params"])
    defaults={k:defaults[k] for k in ("seed","steps","sampler_name","scheduler","cfg")}
    for i,changes in enumerate(cells(j)):
        d=printroom.validate({**settings,**changes})
        image=printroom.render(source,d)
        name=f"{i:03d}"
        record=dict(receipt,settings=d,size=768)
        target=folder/f"images/{name}.png"
        target.write_bytes(printroom.encode(image,record))
        image.thumbnail((320,320),Image.Resampling.LANCZOS)
        image.save(target.with_suffix(".jpg"),quality=94)
        base=f"../runs/fields/{key}"
        entry=dict(k=key,file=f"{base}/images/{name}.png",thumb=f"{base}/images/{name}.jpg",
                   meta=f"{base}/metadata/{name}.json",hash=sha256(target),model="Print room · CPU",
                   imported=True,branchDefaults=defaults,prompt=x["prompt"],plate=d["plate"],printSettings=d,
                   params=dict(width=768,height=768,**{k:d[k] for k in ("palette","blend","finish","opacity")}))
        save_json(folder/f"metadata/{name}.json",dict(record,asset=entry))
        j["images"].append(entry)
    with LOCK:
        persist(j)
        JOBS[key]=j
        for entry in j["images"]:
            FILES[entry["file"]]=entry
    q={"run":key}
    if action=="save":
        q.update(image=j["images"][0]["file"])
    return dict(id=key,url=page_url()+"?"+urlencode(q))


def allowed(path):
    guide = {"spaces.js","studio.html","studio.js","studio.css","shell.js","print.html","print.js","geometry.html","geometry.js","field.html","field.js","live.js","compose.js","field.css","guide.js","catalog.js","index.html"}
    if path.parent == HOME and path.name in guide:
        return True
    scene = ROOT.parent / "creative-intelligence/ancient-alive/scene-02"
    if path.parent == scene and path.name in {"layout.mp4","opening-look-v2.png","reveal.mp4","reveal-layout065.mp4","README.md"}:
        return True
    if path.parent == scene/"receipts" and path.name in {"reveal-receipt.json","reveal-layout065-receipt.json"}:
        return True
    if path.is_relative_to(lab.ROUND):
        return path.suffix in {".png",".json",".html",".mp4",".jpg",".gif"}
    return STORE.visible(path)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT.parent), **kwargs)

    def translate_path(self, path):
        # Preserve existing field URLs when the checkout directory has another name.
        prefix = "/diffusion-experiments/"
        translated = super().translate_path(path)
        if urlsplit(path).path.startswith(prefix):
            logical = ROOT.parent / "diffusion-experiments"
            if Path(translated).is_relative_to(logical):
                relative=Path(translated).relative_to(logical)
                if relative.parts[:2]==("runs","fields") and len(relative.parts)>=3:
                    try:
                        return str(STORE.media("../"+relative.as_posix()))
                    except ValueError:
                        return str(ROOT)
                return str(ROOT / relative)
        return translated

    def send_bytes(self,data,mime):
        self.send_response(200)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        if self.command!="HEAD":
            self.wfile.write(data)

    def dispatch(self,post=False):
        member=getattr(self.server,"members",False)
        host=studios.MEMBERS if member else HOST
        if self.headers.get("Host")!=host:
            return self.send_error(403)
        shared=self.path.startswith("/shared/")
        if shared:
            self.path=self.path[len("/shared"):]
        if post and (self.headers.get("Origin")!="http://"+host or
            self.headers.get("Content-Type")!="application/json" or self.headers.get("X-Field")!="1"):
            return self.send_error(403)
        sc=studios.Studio(shared=shared)
        if member:
            if post and self.path=="/api/login":
                try:
                    size=int(self.headers.get("Content-Length","0"))
                    token=studios.login(json.loads(self.rfile.read(size))) if 0<size<=4096 else None
                except (ValueError,AttributeError,TypeError):
                    token=None
                if not token:
                    return self.reply(dict(error="Sign-in failed. Check membership and NAS access, or retry later."),403)
                self.send_response(204)
                self.send_header("Set-Cookie","sc_member="+token+"; HttpOnly; SameSite=Strict; Path=/")
                return self.end_headers()
            logout=post and self.path=="/api/logout"
            sc=studios.identify(self.headers.get("Cookie",""),shared,logout)
            if logout:
                self.send_response(204)
                self.send_header("Set-Cookie","sc_member=; Max-Age=0; HttpOnly; SameSite=Strict; Path=/")
                return self.end_headers()
            if not sc:
                if not post and (urlsplit(self.path).path.endswith(".html") or self.path=="/"):
                    return self.send_bytes((HOME/"signin.html").read_bytes(),"text/html; charset=utf-8")
                return self.reply(dict(error="Sign in again."),401)
            if (post or self.path.startswith("/api/fields")) and self.headers.get("X-Studio")!=sc.session:
                return self.reply(dict(error="Account changed. Reload this page."),401)
        ctx=current.set(sc)
        try:
            return self.post() if post else self.get()
        finally:
            current.reset(ctx)

    def do_POST(self):
        self.dispatch(True)

    def do_GET(self):
        self.dispatch()

    def end_headers(self):
        self.send_header("Cache-Control","no-store")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Cross-Origin-Resource-Policy","same-origin")
        self.send_header("X-Frame-Options","SAMEORIGIN" if urlsplit(self.path).path == URL.replace("field.html","geometry.html") else "DENY")
        self.send_header("X-Content-Type-Options","nosniff")
        super().end_headers()

    def reply(self, obj, code=200):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def post(self):
        try:
            size = int(self.headers.get("Content-Length","0"))
            if not 0 < size <= 1000000:
                raise ValueError("Invalid request length")
            d = json.loads(self.rfile.read(size))
            if self.path=="/api/share":
                with PRINT_LOCK:
                    return self.reply(publish(d))
            if self.path in ("/api/collection-preview","/api/collect"):
                with LOCK:
                    item = image_for(d["file"])
                    if not item or item["hash"]!=d["hash"]:
                        raise ValueError("Choose an image in this library.")
                    technique = collect_art.make_note(item,JOBS,FILES,page_url())
                config=current.get().library()
                collection = config.get("collection",collect_art.PROJECT)
                if self.path == "/api/collection-preview":
                    try:
                        collect_art.destination(config)
                        problem = ""
                    except (OSError,ValueError) as exc:
                        problem = str(exc)
                    return self.reply(dict(collection=collection,technique=technique,problem=problem))
                return self.reply(collect_art.save(config,STORE,item,technique,
                    d.get("collection",collection),d.get("observation","")))
            if self.path == "/api/print":
                with PRINT_LOCK:
                    result=print_request(d)
                if isinstance(result,dict):
                    return self.reply(result)
                self.send_response(200)
                self.send_header("Content-Type","image/png")
                self.send_header("Content-Length",str(len(result)))
                self.end_headers()
                return self.wfile.write(result)
            if self.path == "/api/resolve":
                with LOCK:
                    result=resolve(d["url"])
                return self.reply(result)
            if self.path == "/api/draft":
                from urllib.parse import urlencode
                d=normalize(d)
                x,axes=spec(d)
                if axes["mode"]=="prompt":
                    raise ValueError("Prompt fields support plan and start. Draft links require an image.")
                key=uuid.uuid4().hex
                folder=STORE.local/"drafts"
                folder.mkdir(exist_ok=True)
                axes.pop("geometry",None)
                draft=dict(**current.get().stamp(),file=x["file"],hash=x["hash"],**axes)
                if axes["mode"]=="compose":
                    draft["mask"]=d["mask"]
                save_json(folder/(key+".json"),draft)
                query=urlencode(dict(run=x["k"],image=x["file"],draft=key))
                return self.reply({"url":page_url()+"?"+query})
            if self.path == "/api/preview":
                m=d["mask"]
                mask=comp.paint(m,comp.validate_mask(m))
                return self.reply({"png":base64.b64encode(comp.png(mask)).decode()})
            if self.path == "/api/plan":
                x, axes = spec(normalize(d))
                return self.reply(dict(parent=x["file"],hash=x["hash"],count=len(list(cells(axes))),**axes))
            if self.path == "/api/start":
                return self.reply({"id":start(d)})
            if self.path == "/api/stop":
                with LOCK:
                    j = JOBS[d["id"]]
                    if not current.get().owns(j):
                        raise ValueError("Only the creator can stop a field.")
                    if d.get("queuedOnly") and j["status"]!="queued":
                        raise ValueError("This field has already started. Use Stop after current.")
                    stop(j)
                return self.reply({"ok":True})
            self.send_error(404)
        except OSError:
            traceback.print_exc()
            self.reply({"error":"Storage or local service unavailable. Check the destination and server log."},503)
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError) as exc:
            self.reply({"error":str(exc)},400)

    def get(self):
        sc=current.get()
        route = urlsplit(self.path).path
        if route == "/":
            self.send_response(302)
            self.send_header("Location", sc.prefix+URL.replace("field.html","studio.html"))
            return self.end_headers()
        if route == "/api/storage":
            if sc.host!=HOST or sc.shared:
                return self.reply(dict(fields="Shared studio" if sc.shared else "Personal studio",archives=[],
                    curiosities="Personal library" if sc.library().get("curiosities") else None,collection=collect_art.PROJECT))
            return self.reply(dict(fields=str(STORE.output),archives=[str(p) for p in STORE.roots if p!=STORE.output],
                curiosities=CONFIGURATION.get("curiosities"),collection=CONFIGURATION.get("collection",collect_art.PROJECT)))
        if route == "/api/print":
            return self.reply(dict(defaults=printroom.DEFAULTS,axes=printroom.AXES,palettes=printroom.PALETTES))
        if route == "/api/geometry":
            try:
                q=parse_qs(urlsplit(self.path).query)
                plate=geometry.plate(json.loads(q["plate"][0]), 256 if q.get("thumb")==["1"] else 768, material=q.get("material")==["1"])
            except (ValueError,TypeError,KeyError) as e:
                return self.reply({"error":str(e)},400)
            self.send_response(200)
            self.send_header("Content-Type","image/png")
            self.send_header("Content-Length",str(len(plate)))
            self.end_headers()
            if self.command!="HEAD":
                self.wfile.write(plate)
            return
        if route == "/api/fields":
            with LOCK:
                jobs = sorted((j for j in JOBS.values() if sc.sees(j)), key=lambda j:j["created"], reverse=True)
                if "since" in parse_qs(urlsplit(self.path).query):
                    # Poll for deltas. The image lists are append-only.
                    try:
                        counts = json.loads(parse_qs(urlsplit(self.path).query)["since"][0])
                        if not isinstance(counts, dict) or any(type(n) is not int or n < 0 for n in counts.values()):
                            raise ValueError
                    except ValueError:
                        return self.reply({"error":"Invalid field counts"},400)
                    data = [dict(j, images=j["images"][counts.get(j["id"],0):]) for j in jobs]
                else:
                    data = [dict(j, images=list(j["images"])) for j in jobs]
            for row in data:
                row["mine"]=sc.owns(row)
                if sc.host!=HOST and row.get("error"):
                    row["error"]="Generation failed. Ask the host to check the worker."
            return self.reply(data)
        path = Path(self.translate_path(self.path)).resolve()
        if not allowed(path) or not path.is_file():
            return self.send_error(404)
        if path.parent==HOME:
            if path.name=="catalog.js" and sc.area!="owner":
                rows=[x for x in FILES.copy().values() if x["k"]=="seedplates"]
                return self.send_bytes(("const studies="+json.dumps(dict(seedplates=rows))).encode(),"text/javascript")
            if path.suffix==".html":
                config=dict(user=sc.user,shared=sc.shared,member=sc.host!=HOST,session=sc.session)
                script="<script>window.shadowStudio="+json.dumps(config)+"</script>"
                html=path.read_text(encoding="utf8")
                pos=html.index("<script")
                return self.send_bytes((html[:pos]+script+html[pos:]).encode(),"text/html; charset=utf-8")
        elif STORE.visible(path):
            if not visible(path.parent.parent.name):
                return self.send_error(404)
        elif sc.area!="owner":
            return self.send_error(404)
        if self.command == "HEAD":
            return super().do_HEAD()
        return super().do_GET()

    do_HEAD = do_GET


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1",8191), Handler)
    if not (HOME / "catalog.js").exists():
        raise SystemExit("Missing field catalog. For a new library run scripts/init_studio.py. For an existing one restore the catalog.")
    load()
    for x in sharing.starters(STORE):
        FILES[x["file"]]=dict(x,k="seedplates")
    if studios.NAS:
        members=ThreadingHTTPServer(("127.0.0.1",8192), Handler)
        members.members=True
        threading.Thread(target=members.serve_forever,daemon=True).start()
    threading.Thread(target=serve_queue,daemon=True).start()
    print(f"Field ready at http://{HOST}/", flush=True)
    server.serve_forever()
