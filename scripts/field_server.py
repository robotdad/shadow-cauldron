"""Loopback-only server for recorded and nested SDXL fields."""
import base64
import copy
import json
import os
import subprocess
import threading
import traceback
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
from sweep import ROOT, RUNTIME, FORGE, api, save_json, sha256

HOME = ROOT / "field-guide"
OUT = ROOT / "runs/fields"
HOST = "127.0.0.1:8191"
URL = "/diffusion-experiments/field-guide/field.html"
LOCK = threading.RLock()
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
    path = OUT / j["id"] / "field.json"
    temp = path.with_suffix(".tmp")
    save_json(temp, j)
    os.replace(temp, path)


def load():
    OUT.mkdir(parents=True, exist_ok=True)
    catalog = json.loads((HOME / "catalog.js").read_text(encoding="utf-8").removeprefix("const studies="))
    for k, rows in catalog.items():
        if isinstance(rows, list):
            for x in rows:
                FILES[x["file"]] = dict(x, k=k)
    for path in OUT.glob("*/field.json"):
        j = json.loads(path.read_text(encoding="utf-8"))
        if j["status"] in ACTIVE:
            j.update(status="interrupted", error="Check Comfy history and saved receipts before retrying.")
            persist(j)
        JOBS[j["id"]] = j
        for x in j["images"]:
            FILES[x["file"]] = x


def resolve(url):
    u = urlsplit(url)
    if u.scheme=="http" and u.netloc==HOST and u.path==URL.replace("field.html","print.html"):
        from urllib.parse import urlencode
        q=parse_qs(u.query)
        ref=resolve("http://"+HOST+URL+"?"+urlencode({"image":q["image"][0]}))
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
    if file:
        x = FILES.get(file)
        if not x or (run and x["k"] != run):
            raise ValueError("Unknown image in this field.")
        run = x["k"]
    if "draft" in q:
        draft_id=q["draft"][0]
        if len(draft_id)!=32 or any(c not in "0123456789abcdef" for c in draft_id):
            raise ValueError("Invalid draft ID.")
        path=OUT/"drafts"/(draft_id+".json")
        if not path.is_file():
            raise ValueError("Unknown draft.")
        draft=json.loads(path.read_text(encoding="utf-8"))
        if not file or draft["file"]!=file or draft["hash"]!=FILES[file]["hash"]:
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
            d={**ref["draft"],**d}
        if not x:
            raise ValueError("Choose one image from the resolved field.")
        d.update(file=x["file"],hash=x["hash"])
    if "reuseMask" in d:
        ref=d.pop("reuseMask")
        if ref not in JOBS or JOBS[ref].get("mode")!="compose":
            raise ValueError("Choose a Compose field ID.")
        d["mask"]=json.loads((OUT/ref/"inputs/paint.json").read_text(encoding="utf-8"))
    allowed_keys={"file","hash","mode","prompt","denoise","mask","plate","mix","axis","values","rowAxis","rowValues"}
    if set(d)-allowed_keys:
        raise ValueError("Unexpected field options.")
    return d


def validate(d):
    if not isinstance(d, dict):
        raise ValueError("Invalid request")
    x = FILES.get(d.get("file"))
    if not x or x["hash"] != d.get("hash"):
        raise ValueError("Choose an original from this catalog.")
    axis, values = d.get("axis"), d.get("values")
    mode = d.get("mode","replay")
    if x.get("imported") and mode=="replay":
        raise ValueError("This reference edit has no ComfyUI graph. Use Evolve or Compose.")
    available = set(x["params"])-set(comp.GEO)-set(PLATE_AXES) if mode=="replay" else set(comp.BASE)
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
    if mode not in ("replay","evolve","compose","seed"):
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
        if mode!="seed":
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
        if any(j["status"] in ACTIVE for j in JOBS.values()):
            raise ValueError("Another field is active. Open Experiments to check it.")
        key = "field-" + uuid.uuid4().hex[:12]
        path = OUT / key
        path.mkdir()
        for sub in ("images", "noise", "graphs", "metadata", "inputs"):
            (path / sub).mkdir()
        if axes["mode"]=="compose":
            save_json(path/"inputs/paint.json", d["mask"])
        j = dict(id=key, parent=x["file"], parentRun=x["k"], parentHash=x["hash"],
                 **axes, created=datetime.now(timezone.utc).isoformat(),
                 status="queued", images=[])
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
        threading.Thread(target=work, args=(j, x), daemon=True).start()
        return key


def prepare(x):
    src = HOME / x["file"]
    if sha256(src) != x["hash"]:
        raise ValueError("Parent PNG has changed.")
    if x.get("starter"):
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
    path = OUT / k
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


def work(j, x):
    try:
        graph, ctx = prepare(x)
        if x.get("imported"):
            x=dict(file=x["file"],hash=x["hash"],model=lab.MODEL,
                   prompt=x["prompt"],params=x["branchDefaults"])
        mask=None
        if j["mode"]=="seed":
            graph,ctx,x=comp.seed_graph(j,x,OUT/j["id"])
        elif j["mode"]!="replay":
            path=OUT/j["id"]
            if j["mode"]=="compose":
                mask=json.loads((path/"inputs/paint.json").read_text(encoding="utf-8"))
            graph,ctx,x=comp.create(j,x,HOME/x["file"],path,mask)
            x.pop("plate",None)
            if mask and "plate" in mask:
                ctx["plate"]=x["plate"]=geometry.recipe(mask["plate"])
        grid = list(cells(j))
        for i, v in enumerate(grid):
            with LOCK:
                if j["status"] == "stopping":
                    break
                j.update(status="running")
                persist(j)
            q = api("queue")
            if q["queue_running"] or q["queue_pending"]:
                raise ValueError("Comfy queue busy. Existing jobs were left alone.")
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
        x=FILES.get(data["file"])
        if not x or x["hash"]!=data["hash"]:
            raise ValueError("Unknown source")
    path=HOME/x["file"]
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
    folder=OUT/key
    for sub in ("images","metadata"):
        (folder/sub).mkdir(parents=True)
    j=dict(id=key,parentRun=x["k"],mode="print",axis=axis,values=values,rowAxis=row,rowValues=rows,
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
    return dict(id=key,url="http://"+HOST+URL+"?"+urlencode(q))


def allowed(path):
    guide = {"print.html","print.js","geometry.html","geometry.js","field.html","field.js","live.js","compose.js","field.css","guide.js","catalog.js","index.html"}
    if path.parent == HOME and path.name in guide:
        return True
    scene = ROOT.parent / "creative-intelligence/ancient-alive/scene-02"
    if path.parent == scene and path.name in {"layout.mp4","opening-look-v2.png","reveal.mp4","reveal-layout065.mp4","README.md"}:
        return True
    if path.parent == scene/"receipts" and path.name in {"reveal-receipt.json","reveal-layout065-receipt.json"}:
        return True
    if path.is_relative_to(lab.ROUND):
        return path.suffix in {".png",".json",".html",".mp4",".jpg",".gif"}
    return path.is_relative_to(OUT) and path.parent.name in {"images","metadata","noise","inputs"} and path.suffix in {".png",".json",".jpg"}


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
                return str(ROOT / Path(translated).relative_to(logical))
        return translated

    def end_headers(self):
        self.send_header("Cache-Control", "private, max-age=86400" if self.path.endswith((".jpg",".png")) else "no-store")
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

    def do_POST(self):
        if (self.headers.get("Host") != HOST or self.headers.get("Origin") != "http://"+HOST
            or self.headers.get("Content-Type") != "application/json" or self.headers.get("X-Field") != "1"):
            return self.send_error(403)
        try:
            size = int(self.headers.get("Content-Length","0"))
            if not 0 < size <= 1000000:
                raise ValueError("Invalid request length")
            d = json.loads(self.rfile.read(size))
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
                key=uuid.uuid4().hex
                folder=OUT/"drafts"
                folder.mkdir(exist_ok=True)
                axes.pop("geometry",None)
                draft=dict(file=x["file"],hash=x["hash"],**axes)
                if axes["mode"]=="compose":
                    draft["mask"]=d["mask"]
                save_json(folder/(key+".json"),draft)
                query=urlencode(dict(run=x["k"],image=x["file"],draft=key))
                return self.reply({"url":"http://"+HOST+URL+"?"+query})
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
                    if j["status"] in ACTIVE:
                        j.update(status="stopping")
                        persist(j)
                return self.reply({"ok":True})
            self.send_error(404)
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError) as exc:
            self.reply({"error":str(exc)},400)

    def do_GET(self):
        if self.headers.get("Host") != HOST:
            return self.send_error(403)
        route = urlsplit(self.path).path
        if route == "/":
            self.send_response(302)
            self.send_header("Location", URL)
            return self.end_headers()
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
                jobs = sorted(JOBS.values(), key=lambda j:j["created"], reverse=True)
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
            return self.reply(data)
        path = Path(self.translate_path(self.path)).resolve()
        if not allowed(path) or not path.is_file():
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
    print(f"Field ready at http://{HOST}/", flush=True)
    server.serve_forever()
