"""Loopback-only server for recorded and nested SDXL fields."""
import sys
import base64
import json
import os
import threading
import traceback
import uuid
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, urlencode

from PIL import Image
import field_queue as queue
from field_queue import ACTIVE
from field_spec import CHOICES, RANGES, PLATE_AXES, cells, prompt_source
import composition as comp
import geometry
import printroom
import constructions
import collect_art
import sharing
import workbench
import studios
from studios import current
from storage import STORE, CONFIGURATION
from sweep import ROOT, save_json, sha256

HOME = ROOT / "field-guide"
HOST = "127.0.0.1:8191"
URL = "/diffusion-experiments/field-guide/field.html"
LOCK = threading.RLock()
JOBS = {}
RENDER = None
FILES = {}


def persist(j):
    queue.persist(STORE,j)


def remember(j):
    JOBS[j["id"]]=j
    for x in j["images"]:
        FILES[x["file"]]=x


def refresh():
    # Only active manifests can change outside this process.
    with LOCK:
        for j in list(JOBS.values()):
            if j["status"] in ACTIVE or j["status"]=="importing":
                remember(queue.read(STORE,j["id"]))


def catalog_path():
    return STORE.project / "field-guide" / "catalog.js"


def load():
    STORE.local.mkdir(parents=True, exist_ok=True)
    catalog = json.loads(catalog_path().read_text(encoding="utf-8").removeprefix("const studies="))
    for k, rows in catalog.items():
        if isinstance(rows, list):
            for x in rows:
                FILES[x["file"]] = dict(x, k=k)
    for path in STORE.manifests():
        remember(queue.read(STORE,path.parent.name))


def visible(run):
    if run in JOBS:
        return current.get().sees(JOBS[run])
    if run and run.startswith("field-"):
        return False
    if run=="seedplates":
        return current.get().area!="owner"
    return current.get().area=="owner"


EXPORT_SLOT=threading.BoundedSemaphore(1)


def export_motion(d):
    """Rotate a finished loop on CPU. Never accept a path, URL or encoder options."""
    import shutil
    import subprocess
    import tempfile
    with LOCK:
        x=image_for(d["file"])
        if not x or not x.get("clip") or x["hash"]!=d["hash"]:
            raise ValueError("Reopen the finished clip.")
        job=JOBS[x["k"]]
        spec=job.get("motion",{})
        n=spec.get("frames",0)
        start,copies=d["start"],d["copies"]
        if (job["status"]!="complete" or job.get("binned") or not spec.get("loop")
                or type(n)!=int or not 1<=n<=255 or spec.get("fps")!=24
                or type(start)!=int or not 0<=start<n or type(copies)!=int or not 1<=copies<=3):
            raise ValueError("Choose a frame in a finished loop and one to three passes.")
        src=STORE.media(x["clip"])
        if not STORE.visible(src) or src.name!="h3.mp4":
            raise ValueError("Invalid motion clip.")
    if not EXPORT_SLOT.acquire(blocking=False):
        raise ValueError("Another export is running. Try again in a moment.")
    try:
        exe=shutil.which("ffmpeg")
        if not exe:
            from imageio_ffmpeg import get_ffmpeg_exe
            exe=get_ffmpeg_exe()
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"motion.mp4"
            args=[exe,"-nostdin","-v","error","-xerror","-stream_loop",str(copies-1+bool(start)),
                  "-threads","2","-protocol_whitelist","file","-f","mov","-i",str(src),"-an","-map","0:v:0",
                  "-map_metadata","-1"]
            if start:
                args+=["-vf",f"trim=start_frame={start}:end_frame={start+n*copies},settb=1/24,setpts=N",
                       "-r","24","-c:v","libx264","-threads","2","-crf","14","-pix_fmt","yuv420p"]
            else:
                args+=["-c:v","copy"]
            subprocess.run(args+["-movflags","+faststart",str(dest)],check=True,timeout=90)
            return dest.read_bytes()
    except (ImportError,RuntimeError,OSError,subprocess.SubprocessError) as exc:
        raise ValueError("Export unavailable. Save the original MP4 or check FFmpeg.") from exc
    finally:
        EXPORT_SLOT.release()


def image_for(ref):
    x=FILES.get(ref)
    return x if x and visible(x["k"]) else None


def page_url():
    sc=current.get()
    return sc.origin+sc.prefix+URL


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
    if d.get("comparison") is True or d.get("clip") is True:
        media="clip" if d.get("clip") is True else "comparison"
        if len(rows)!=1 or not rows[0].get(media) or current.get().provider!="host":
            raise ValueError("Choose one completed motion comparison.")
        parent=JOBS[rows[0]["k"]]
        if not current.get().owns(parent) or parent["status"]!="complete":
            raise ValueError("Choose your own finished comparison.")
        job=sharing.snapshot(STORE,rows,"",frames=parent["motion"]["frames"],media=media)
        if media=="clip" and "loop" in parent["motion"]:
            job["motion"]["loop"]=parent["motion"]["loop"]
    else:
        job=sharing.snapshot(STORE,rows,d.get("prompt",""))
    with LOCK:
        persist(job)
        JOBS[job["id"]]=job
        FILES.update({x["file"]:x for x in job["images"]})
    return dict(id=job["id"],count=len(rows))


def idea_url(key):
    return page_url().replace("field.html","studio.html")+"?idea="+key


def resolve(url):
    u = urlsplit(url)
    sc=current.get()
    if u.scheme+"://"+u.netloc!=sc.origin or u.path.startswith("/shared/")!=sc.shared:
        raise ValueError("Open the link in the correct studio.")
    u=u._replace(scheme="http",netloc=HOST,path=u.path.removeprefix(sc.prefix))
    if u.scheme=="http" and u.netloc==HOST and u.path==URL.replace("field.html","studio.html"):
        from urllib.parse import urlencode
        args=parse_qs(u.query,keep_blank_values=True)
        if "idea" in args:
            if sc.shared or set(args)!={"idea"} or len(args["idea"])!=1:
                raise ValueError("Open this idea in your personal studio.")
            with LOCK:
                item=workbench.studio_work(STORE,sc,dict(action="open",id=args["idea"][0]),JOBS,FILES)
            if item["tool"]!="idea" or item.get("binned"):
                raise ValueError("Choose an active idea.")
            return dict(run=None,image=None,images=[],lineage=[],draft=item["state"],
                        idea=dict(id=item["id"],revision=item["revision"],previous=item.get("previous")))
        if "palettes" in args:
            ref=resolve(page_url()+"?"+urlencode({"image":args["image"][0]})) if args.get("image") else {}
            settings=printroom.validate(json.loads(args["settings"][0])) if "settings" in args else None
            return dict(ref,colorSettings=settings,axis=args.get("axis",["hue"])[0])
        recipe=json.loads(args["recipe"][0])
        recipe["settings"]=printroom.validate(recipe["settings"])
        ref=resolve(page_url()+"?"+urlencode({"image":recipe["image"]})) if recipe.get("image") else {}
        return dict(ref,incantation=recipe)
    if u.path==URL.replace("field.html","construction.html"):
        from urllib.parse import urlencode
        q=parse_qs(u.query)
        ref=resolve(page_url()+"?"+urlencode({"image":q["image"][0]}))
        if "layers" in q:
            ref["construction"]=constructions.validate(json.loads(q["layers"][0]))
        return ref
    if u.scheme=="http" and u.netloc==HOST and u.path==URL.replace("field.html","print.html"):
        from urllib.parse import urlencode
        q=parse_qs(u.query)
        ref=resolve(page_url()+"?"+urlencode({"image":q["image"][0]}))
        if "layers" in q:
            ref["printLayers"]=printroom.validate_layers(json.loads(q["layers"][0]))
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
    while k in JOBS and visible(k):
        j = JOBS[k]
        item = {key:v for key,v in j.items() if key not in ("images","_until","_attempt")}
        if not sc.operator:
            item.pop("error", None)
        chain.append(item)
        k = j["parentRun"]
    result=dict(run=run, draft=draft, image=FILES.get(file), images=[] if file else rows, lineage=chain[::-1])
    if file and any(item.get("mode")=="import" for item in chain):
        result["creativeHistory"]=creative_history(FILES[file])
    return result


def normalize(d,idea_source=None):
    if not isinstance(d,dict):
        raise ValueError("Expected a field request.")
    d=dict(d)
    if "url" in d:
        ref=resolve(d.pop("url"))
        x=ref.get("image")
        if ref.get("draft"):
            d={**{k:v for k,v in ref["draft"].items() if k not in ("studio","author")},**d}
        if ref.get("draft") and ref["draft"].get("mode")=="prompt":
            if d.get("mode")!="prompt":
                raise ValueError("An idea starts a prompt field.")
            if idea_source is not None:
                idea_source.update(ref["idea"])
        elif not x:
            raise ValueError("Choose one image from the resolved field.")
        else:
            d.update(file=x["file"],hash=x["hash"])
    if "reuseMask" in d:
        ref=d.pop("reuseMask")
        if ref not in JOBS or not visible(ref) or JOBS[ref].get("mode")!="compose":
            raise ValueError("Choose a Compose field ID.")
        d["mask"]=json.loads((STORE.folder(ref)/"inputs/paint.json").read_text(encoding="utf-8"))
    allowed_keys={"file","hash","mode","prompt","denoise","mask","plate","mix","axis","values","rowAxis","rowValues"}
    if d.get("mode")=="prompt":
        allowed_keys={"mode","prompt","negative","base","axis","values","rowAxis","rowValues"}
        if not current.get().shared:
            allowed_keys.add("concept")
    if RENDER and "target" in d:
        allowed_keys.add("target")
        if d["target"]!="auto" and (d["target"] not in RENDER.config or
                                    RENDER.workers.get(d["target"],{}).get("h3")):
            raise ValueError("Unknown worker")
    if set(d)-allowed_keys:
        raise ValueError("Unexpected field options.")
    return d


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
            if "concept" in d:
                concept=d["concept"]
                limits={"title":100,"brief":2000,"direction":2000}
                if (not isinstance(concept,dict) or set(concept)!=set(limits) or
                        any(not isinstance(concept[k],str) or not concept[k].strip()
                            or len(concept[k])>n for k,n in limits.items())):
                    raise ValueError("Supply a title, brief and creative direction.")
                axes["concept"]=concept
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


def transform_available():
    sc=current.get()
    if RENDER is not None:
        return sc.provider=="host" and not sc.shared and not sc.readonly and RENDER.status()["ideogram"]
    return (sc.operator and sc.area=="owner" and not sc.readonly
            and queue.online(STORE,"ideogram"))


def creative_history(image):
    """Trace the selected cell through independent edits and in-field sequences."""
    chain=[]
    seen=set()
    while image and image.get("k") in JOBS:
        field=JOBS[image["k"]]
        source=field["parent"]
        if image["file"] in seen:
            raise ValueError("Circular edit history.")
        seen.add(image["file"])
        if field.get("mode")=="import":
            step=image.get("editStep",{})
            source=step.get("source",source)
            story=field["story"]
            if step:
                story=dict(story,title=step["title"],editPrompt=step["instruction"])
            chain.append(dict(field=field["id"],model=image["model"],hash=image["hash"],
                parent=source,parentHash=step.get("sourceHash",field["parentHash"]),story=story))
            if not source and story.get("reference"):
                break
            parent=image_for(source)
            if not parent or parent["hash"]!=chain[-1]["parentHash"]:
                raise ValueError("Cannot verify the source of this edit.")
            if source!=field["parent"] and parent["k"]!=field["id"]:
                raise ValueError("Unexpected reference outside this field.")
            image=parent
        else:
            image=image_for(source) if source else None
    return chain[::-1]


def start(d):
    with LOCK:
        source={}
        d = normalize(d,source)
        x, axes = spec(d)
        if RENDER is not None:
            if not RENDER.config:
                raise ValueError("No generation workers configured.")
            axes.update(target=d.get("target","auto"),requiresLab=x.get("params",{}).get("noise_kind")=="geometry")
        elif not (queue.spool(STORE)/"configured").is_file():
            raise ValueError("Start the SDXL worker with python scripts/field_worker.py in the ComfyUI environment after setting up ComfyUI. See AGENTS.md. Geometry and Print room work on CPU.")
        history=creative_history(x)
        key = "field-" + uuid.uuid4().hex[:12]
        path = STORE.create(key)
        for sub in ("images", "noise", "graphs", "metadata", "inputs"):
            (path / sub).mkdir()
        if axes["mode"]=="compose":
            save_json(path/"inputs/paint.json", d["mask"])
        j = dict(**current.get().stamp(),id=key, parent=x["file"], parentRun=x["k"], parentHash=x["hash"],
                 **axes, created=datetime.now(timezone.utc).isoformat(),
                 status="queued", queueVersion=1, images=[])
        if "concept" in axes:
            j["displayName"]=axes["concept"]["title"]
        if source:
            j["idea"]=source
        if history:
            j["creativeHistory"]=history
        queue.enqueue(STORE,j)
        remember(j)
        return key


def stop(j,queued_only=False):
    with LOCK:
        updated=queue.cancel(STORE,j["id"],queued_only)
        remember(updated)


PURGE_LOCK = threading.Lock()
PRINT_LOCK = threading.BoundedSemaphore(3)


def construction_request(data):
    from urllib.parse import urlencode
    with LOCK:
        x=image_for(data["file"])
        if not x or x["hash"]!=data["hash"]:
            raise ValueError("Unknown source")
    path=STORE.media(x["file"])
    if sha256(path)!=x["hash"]:
        raise ValueError("Source has changed")
    index,axis=data["index"],data["axis"]
    series=constructions.series(data["layers"],index,axis,data.get("inks"))
    receipt=dict(parent=x["file"],parentHash=x["hash"],version=1,index=index)
    defaults=x.get("branchDefaults",x["params"])
    defaults={k:defaults[k] for k in ("seed","steps","sampler_name","scheduler","cfg")}
    with Image.open(path) as im:
        source=im.convert("RGB")
    key="field-"+uuid.uuid4().hex[:12]
    folder=STORE.create(key)
    for sub in ("images","metadata"):
        (folder/sub).mkdir(parents=True)
    j=dict(**current.get().stamp(),id=key,parentRun=x["k"],mode="construction",axis=axis,
           values=[v for v,_ in series],rowAxis=None,rowValues=[],created=datetime.now(timezone.utc).isoformat(),
           status="complete",images=[],**receipt)
    for i,(value,layers) in enumerate(series):
        image=constructions.render(source,layers)
        name=f"{i:03d}"
        record=dict(receipt,layers=layers)
        target=folder/f"images/{name}.png"
        constructions.save(image,target,record)
        base=f"../runs/fields/{key}"
        entry=dict(k=key,file=f"{base}/images/{name}.png",thumb=f"{base}/images/{name}.jpg",
                   meta=f"{base}/metadata/{name}.json",hash=sha256(target),model="Constructions · CPU",
                   imported=True,branchDefaults=defaults,prompt=x["prompt"],construction=layers,
                   params=dict(width=image.width,height=image.height,**{axis:value}))
        image.thumbnail((320,320),Image.Resampling.LANCZOS)
        image.save(target.with_suffix(".jpg"),quality=94)
        save_json(folder/f"metadata/{name}.json",dict(record,asset=entry))
        j["images"].append(entry)
    with LOCK:
        persist(j)
        remember(j)
    return dict(id=key,url=page_url()+"?"+urlencode(dict(run=key)))


def layered_print(data, x, path):
    from urllib.parse import urlencode
    action=data.get("action","preview")
    layers=printroom.validate_layers(data["layers"])
    receipt=dict(parent=x["file"],parentHash=x["hash"],version=2)
    with Image.open(path) as im:
        source=im.convert("RGB")
    if action in ("preview","thumb","download"):
        size={"preview":768,"thumb":240,"download":1200}[action]
        image=printroom.render_layers(source,layers,size)
        return printroom.encode(image,dict(receipt,layers=layers,size=size))
    if not any(l["visible"] and l["opacity"] for l in layers):
        raise ValueError("Add a visible layer first.")
    if action in ("variations","field"):
        receipt.update(index=data["index"],variation=data["axis"],figure=data.get("figure",0))
        series=printroom.layer_series(layers,data["index"],data["axis"],receipt["figure"])
        if action=="variations":
            proofs=[]
            for value,stack in series:
                proof=printroom.render_layers(source,stack,240)
                png=printroom.encode(proof,dict(receipt,layers=stack,size=240))
                proofs.append(dict(value=value,layer=stack[data["index"]],proof=base64.b64encode(png).decode("ascii")))
            return dict(variants=proofs)
    elif action=="save":
        series=[("Print",layers)]
    else:
        raise ValueError("Unknown layer action.")
    key="field-"+uuid.uuid4().hex[:12]
    folder=STORE.create(key)
    for sub in ("images","metadata"):
        (folder/sub).mkdir(parents=True)
    j=dict(**current.get().stamp(),id=key,parentRun=x["k"],mode="layers",axis="printLayer",
           values=[v for v,_ in series],rowAxis=None,rowValues=[],created=datetime.now(timezone.utc).isoformat(),
           status="complete",images=[],**receipt)
    defaults=x.get("branchDefaults",x["params"])
    defaults={k:defaults[k] for k in ("seed","steps","sampler_name","scheduler","cfg")}
    base=f"../runs/fields/{key}"
    for i,(value,stack) in enumerate(series):
        name=f"{i:03d}"
        image=printroom.render_layers(source,stack)
        record=dict(receipt,layers=stack,size=1200,value=value)
        target=folder/f"images/{name}.png"
        target.write_bytes(printroom.encode(image,record))
        entry=dict(k=key,file=f"{base}/images/{name}.png",thumb=f"{base}/images/{name}.jpg",
                   meta=f"{base}/metadata/{name}.json",hash=sha256(target),model="Layered print · CPU",
                   imported=True,branchDefaults=defaults,prompt=x["prompt"],printLayers=stack,
                   params=dict(width=image.width,height=image.height,printLayer=value))
        image.thumbnail((320,320),Image.Resampling.LANCZOS)
        image.save(target.with_suffix(".jpg"),quality=94)
        save_json(folder/f"metadata/{name}.json",dict(record,asset=entry))
        j["images"].append(entry)
    with LOCK:
        persist(j)
        remember(j)
    query=dict(run=key)
    if action=="save":
        query.update(image=j["images"][0]["file"])
    return dict(id=key,url=page_url()+"?"+urlencode(query))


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
    if "layers" in data:
        return layered_print(data,x,path)
    settings=printroom.validate(data["settings"])
    receipt=dict(parent=x["file"],parentHash=x["hash"],version=1)
    with Image.open(path) as im:
        source=im.convert("RGB")
    if action in ("preview","thumb","download"):
        size=220 if action=="thumb" else 768
        result=printroom.render(source,settings,size)
        return printroom.encode(result,dict(receipt,settings=settings,size=size))
    if action=="variations":
        variants=printroom.color_series(settings,data["axis"])
        for variant in variants:
            proof=printroom.render(source,variant["settings"],220)
            packet=printroom.encode(proof,dict(receipt,settings=variant["settings"],size=220))
            variant["proof"]=base64.b64encode(packet).decode("ascii")
        return dict(variants=variants)
    if action not in ("save","field","color"):
        raise ValueError("Unknown action")
    axis="palette"
    row=None
    values=[settings["palette"]]
    rows=[]
    if action=="color":
        axis=data["axis"]
        variants=printroom.color_series(settings,axis)
        values=[variant["value"] for variant in variants]
        if len({tuple(v["settings"]["colors"]) for v in variants})<8:
            raise ValueError("Some palettes are identical. Choose a different axis or add more color.")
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
    j=dict(**current.get().stamp(),id=key,parentRun=x["k"],mode="color" if action=="color" else "print",axis=axis,values=values,rowAxis=row,rowValues=rows,
           created=datetime.now(timezone.utc).isoformat(),status="complete",images=[],**receipt)
    defaults=x.get("branchDefaults",x["params"])
    defaults={k:defaults[k] for k in ("seed","steps","sampler_name","scheduler","cfg")}
    for i,changes in enumerate(cells(j)):
        d=variants[i]["settings"] if action=="color" else printroom.validate({**settings,**changes})
        image=printroom.render(source,d)
        name=f"{i:03d}"
        record=dict(receipt,settings=d,size=768)
        target=folder/f"images/{name}.png"
        if action=="color":
            record.update(axis=axis,value=values[i],baseColors=settings["colors"])
        width,height=image.size
        target.write_bytes(printroom.encode(image,record))
        image.thumbnail((320,320),Image.Resampling.LANCZOS)
        image.save(target.with_suffix(".jpg"),quality=94)
        base=f"../runs/fields/{key}"
        entry=dict(k=key,file=f"{base}/images/{name}.png",thumb=f"{base}/images/{name}.jpg",
                   meta=f"{base}/metadata/{name}.json",hash=sha256(target),model="Print room · CPU",
                   imported=True,branchDefaults=defaults,prompt=x["prompt"],plate=d["plate"],printSettings=d,
                   params=dict(width=width,height=height,**{k:d[k] for k in ("palette","blend","finish","opacity")}))
        if action=="color":
            entry["params"][axis]=values[i]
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


def assistant_model(sc):
    if os.getenv("SHADOW_ASSISTANT_PYTHON") and (sc.operator or sc.provider == "development"):
        from plate_assistant import model_for
        return model_for(sc)


def allowed(path):
    if path.parent == HOME and path.name in {"assistant.css", "assistant.js"}:
        return True
    guide = {"workers.html","spaces.js","studio.html","studio.js","studio.css","shell.js","palettes.js","palettes.css","construction.html","construction.js","construction.css","print.html","print.js","geometry.html","geometry.js","field.html","field.js","live.js","compose.js","guide.js","catalog.js","index.html"}
    if path.parent == HOME and path.name in guide:
        return True
    scene = ROOT.parent / "creative-intelligence/ancient-alive/scene-02"
    if path.parent == scene and path.name in {"layout.mp4","opening-look-v2.png","reveal.mp4","reveal-layout065.mp4","README.md"}:
        return True
    if path.parent == scene/"receipts" and path.name in {"reveal-receipt.json","reveal-layout065-receipt.json"}:
        return True
    if path.is_relative_to(ROOT/"runs/round-02-main"):
        return path.suffix in {".png",".json",".html",".mp4",".jpg",".gif"}
    return STORE.visible(path)


# Image Design is optional. The hosted service never opens a client workspace.
DESIGN_UPLOADS = {}


def design_request(data):
    import hashlib
    import io
    import time
    sc=current.get()
    if sc.readonly or not (sc.operator or sc.provider=="host"):
        raise ValueError("Choose a writable studio.")
    with LOCK:
        x=image_for(data["file"])
        if not x or x["hash"]!=data["hash"]:
            raise ValueError("Select the original image again.")
    if data["action"]=="export":
        path=STORE.media(x["file"])
        if sha256(path)!=x["hash"]:
            raise ValueError("Source changed.")
        with Image.open(path) as raw:
            art=raw.convert("RGBA" if "A" in raw.getbands() else "RGB")
        art.info.clear()
        return dict(name="sc-"+x["hash"]+".png",png=base64.b64encode(comp.png(art)).decode())
    if data["action"]!="return":
        raise ValueError("Unknown exchange action.")
    # Keep each request below the default proxy limit. No temporary public files.
    piece=base64.b64decode(data["chunk"],validate=True)
    offset=data["offset"]
    if not piece or type(offset)!=int or offset<0:
        raise ValueError("Invalid upload.")
    key=(sc.area,sc.session)
    now=time.monotonic()
    with LOCK:
        for stale in list(DESIGN_UPLOADS):
            if now-DESIGN_UPLOADS[stale][0]>120:
                del DESIGN_UPLOADS[stale]
        if offset==0:
            if len(DESIGN_UPLOADS)>=4 and key not in DESIGN_UPLOADS:
                raise ValueError("Other uploads are active. Retry in two minutes.")
            token=uuid.uuid4().hex
            buf=bytearray()
        else:
            _,token,parent,buf=DESIGN_UPLOADS[key]
            if token!=data["upload"] or parent!=x["file"] or len(buf)!=offset:
                raise ValueError("Incomplete upload. Choose the file again.")
        if len(buf)+len(piece)>12*1024*1024:
            raise ValueError("Choose a PNG up to 12 MiB.")
        buf.extend(piece)
        if data.get("last") is not True:
            DESIGN_UPLOADS[key]=(now,token,x["file"],buf)
            return dict(upload=token,offset=len(buf))
        DESIGN_UPLOADS.pop(key,None)
    note=data["note"]
    if not isinstance(note,str) or not 1<=len(note.strip())<=1200:
        raise ValueError("Describe the revision in 1–1200 characters.")
    try:
        with Image.open(io.BytesIO(buf),formats=["PNG"]) as raw:
            if max(raw.size)>4096 or raw.is_animated:
                raise ValueError("Choose a still PNG up to 4096 pixels per side.")
            art=raw.convert("RGBA" if "A" in raw.getbands() else "RGB")
    except (OSError,Image.DecompressionBombError) as exc:
        raise ValueError("Cannot read this PNG.") from exc
    art.info.clear()
    with LOCK:
        if image_for(x["file"])!=x or JOBS.get(x["k"],{}).get("binned"):
            raise ValueError("Source no longer available.")
        field="field-"+uuid.uuid4().hex[:12]
        folder=STORE.create(field)
        for sub in ("images","metadata"):
            (folder/sub).mkdir()
        dest=folder/"images/000.png"
        art.save(dest)
        w,h=art.size
        art.thumbnail((320,320))
        art.convert("RGB").save(dest.with_suffix(".jpg"),quality=92)
        root="../runs/fields/"+field
        created=datetime.now(timezone.utc).isoformat()
        version=hashlib.sha256(buf).hexdigest()
        story=dict(title=note.strip()[:60],provider="Image Design exchange",date=created[:10],
                   decision="Manually selected PNG revision",request=note.strip(),
                   editPrompt=note.strip(),branchPrompt=x.get("prompt",""))
        entry=dict(k=field,file=root+"/images/000.png",thumb=root+"/images/000.jpg",
                   meta=root+"/metadata/000.json",hash=sha256(dest),model=story["provider"],
                   prompt=story["branchPrompt"] or note.strip(),imported=True,
                   branchDefaults=x.get("branchDefaults",x["params"]),params=dict(width=w,height=h))
        from dataclasses import replace
        destination=replace(sc,shared=False)
        job=dict(**destination.stamp(),id=field,mode="import",axis="edit",values=[story["title"]],
                 rowAxis=None,rowValues=[],parent=x["file"],parentHash=x["hash"],parentRun=x["k"],
                 created=created,story=story,designVersion=version,status="complete",images=[entry])
        if sc.shared:
            job.update(parent=None,parentHash=None,parentRun=None,sharedDesignSource=x["file"])
        save_json(folder/"metadata/000.json",dict(asset=entry,story=story,source=x["file"],
                  source_sha256=x["hash"],revision_sha256=version))
        queue.persist(STORE,job)
        remember(job)
    return dict(id=field,url=destination.origin+URL+"?"+urlencode(dict(run=field,image=entry["file"],design=1)))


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
                    return self.reply(dict(error="Sign-in failed. Check your username and password or try again later."),403)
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
        return self.serve_studio(sc,post)

    def serve_studio(self,sc,post):
        if sc.readonly and post and self.path not in {"/api/resolve","/api/plan","/api/preview","/api/print"}:
            return self.reply(dict(error="Read-only session."),403)
        ctx=current.set(sc)
        try:
            if post or self.path.startswith(("/api/fields","/api/worker")):
                try:
                    refresh()
                except (OSError,ValueError):
                    return self.reply(dict(error="Field storage unavailable."),503)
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
        self.send_header("X-Frame-Options","SAMEORIGIN" if urlsplit(self.path).path in {URL.replace("field.html",page) for page in ("geometry.html","construction.html")} else "DENY")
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
            sc=current.get()
            if self.path=="/api/settings":
                workers=[name for name in RENDER.config if not RENDER.workers.get(name,{}).get("h3")] if RENDER else []
                return self.reply(collect_art.settings(STORE,sc,d,workers))
            if self.path=="/api/library":
                return self.reply(collect_art.library_request(sys.modules[__name__],sc,d))
            if (self.path in ("/api/plan","/api/draft","/api/start") and sc.provider=="host"
                    and not sc.shared and not sc.readonly and not d.get("url")):
                prefs=collect_art.preferences(STORE,sc)
                if d.get("mode")=="prompt":
                    base=dict(steps=prefs["steps"],cfg=prefs["guidance"],sampler_name=prefs["sampler"])
                    d["base"]={**base,**d.get("base",{})}
                    if "values" not in d and "axis" not in d:
                        seed=d["base"].get("seed",0)
                        d.update(axis="seed",values=[seed+i for i in range(prefs["count"])])
                    if RENDER and prefs["target"]!="auto":
                        d.setdefault("target",prefs["target"])
                if d.get("mode")=="motion" and d.get("keyframes"):
                    d.setdefault("renderer",prefs["motion"])
            if self.path=="/api/motion-export":
                data=export_motion(d)
                self.send_response(200)
                self.send_header("Content-Type","video/mp4")
                self.send_header("Content-Disposition",'attachment; filename="motion.mp4"')
                self.send_header("Content-Length",str(len(data)))
                self.send_header("Cache-Control","private, no-store")
                self.end_headers()
                return self.wfile.write(data)
            if self.path == "/api/assistant":
                if size > 16000 or not assistant_model(current.get()):
                    return self.reply({"error": "Assistant unavailable."}, 403)
                from plate_assistant import handle
                status, result = handle(current.get(), d)
                return self.reply(result, status)
            if self.path=="/api/work":
                # Drain CPU writers before removing a source, including in-flight branches.
                if d.get("action")=="deleteField":
                    with PURGE_LOCK, PRINT_LOCK, PRINT_LOCK, PRINT_LOCK, LOCK:
                        result=workbench.studio_work(STORE,current.get(),d,JOBS,FILES)
                else:
                    with LOCK:
                        result=workbench.studio_work(STORE,current.get(),d,JOBS,FILES)
                return self.reply(result)
            if self.path=="/api/design":
                with PRINT_LOCK:
                    return self.reply(design_request(d))
            if self.path=="/api/share":
                with PRINT_LOCK:
                    return self.reply(publish(d))
            if self.path in ("/api/collection-preview","/api/collect"):
                with LOCK:
                    item = image_for(d["file"])
                    if not item or item["hash"]!=d["hash"]:
                        raise ValueError("Choose an image in this library.")
                    technique = collect_art.make_note(item,JOBS,FILES,page_url())
                hosted=sc.provider=="host"
                config=collect_art.preferences(STORE,sc) if hosted else sc.library()
                collection = config.get("collection",collect_art.PROJECT)
                if self.path == "/api/collection-preview":
                    try:
                        if hosted:
                            if not config["library"]:
                                raise ValueError("Connect Curiosities in Settings first.")
                        else:
                            collect_art.destination(config)
                        problem = ""
                    except (OSError,ValueError) as exc:
                        problem = str(exc)
                    return self.reply(dict(collection=collection,technique=technique,problem=problem))
                if hosted:
                    return self.reply(collect_art.hosted_save(sc,config,STORE,item,technique,
                        d.get("collection",collection),d.get("observation","")))
                return self.reply(collect_art.save(config,STORE,item,technique,
                    d.get("collection",collection),d.get("observation","")))
            if self.path == "/api/construction":
                with PRINT_LOCK:
                    return self.reply(construction_request(d))
            if self.path == "/api/print":
                if current.get().readonly and d.get("action") not in ("preview","thumb","download","variations"):
                    return self.reply(dict(error="Read-only session."),403)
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
                source={}
                d=normalize(d,source)
                x,axes=spec(d)
                key=uuid.uuid4().hex
                if axes["mode"]=="prompt":
                    sc=current.get()
                    if sc.shared:
                        raise ValueError("Save ideas in your personal studio.")
                    if "target" in d:
                        axes["target"]=d["target"]
                    title=axes.get("concept",{}).get("title") or axes["prompt"][:100]
                    with LOCK:
                        workbench.studio_work(STORE,sc,dict(action="save",tool="idea",id=key,
                            title=title,state=axes,version=0),JOBS,FILES,idea_source=source)
                    return self.reply(dict(url=idea_url(key)))
                folder=STORE.local/"drafts"
                folder.mkdir(exist_ok=True)
                axes.pop("geometry",None)
                draft=dict(**current.get().stamp(),file=x["file"],hash=x["hash"],**axes)
                if axes["mode"]=="compose":
                    draft["mask"]=d["mask"]
                with LOCK:
                    if not image_for(x["file"]):
                        raise ValueError("Source image is no longer available.")
                    save_json(folder/(key+".json"),draft)
                query=urlencode(dict(run=x["k"],image=x["file"],draft=key))
                return self.reply({"url":page_url()+"?"+query})
            if self.path == "/api/preview":
                m=d["mask"]
                mask=comp.paint(m,comp.validate_mask(m))
                return self.reply({"png":base64.b64encode(comp.png(mask)).decode()})
            if self.path in ("/api/start","/api/plan") and d.get("mode")=="motion":
                if RENDER is None:
                    raise ValueError("Motion requires a hosted worker.")
                from render_pool import motion_submit
                with LOCK:
                    result=motion_submit(RENDER.app,current.get(),d,self.path=="/api/plan")
                return self.reply(result)
            if self.path in ("/api/start","/api/plan") and d.get("mode") in ("transform","design"):
                if d["mode"]=="design":
                    if not RENDER or not RENDER.status()["design"] or current.get().provider!="host":
                        raise ValueError("No local Image Design worker is connected.")
                elif not transform_available():
                    raise ValueError("Ideogram is unavailable in this studio.")
                from render_pool import submit
                with LOCK:
                    def source(ref):
                        if isinstance(ref,str):
                            return resolve(ref).get("image")
                        image=image_for(ref["file"])
                        if image and image["hash"]==ref["hash"]:
                            return image
                    result=submit(STORE,current.get(),source,d,self.path=="/api/plan",remember)
                return self.reply(result)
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
                    stop(j,d.get("queuedOnly",False))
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
        if route == "/api/worker":
            if RENDER is not None:
                admin=sc.user in RENDER.admins and not sc.readonly
                if route=="/api/worker" and "detail" in parse_qs(urlsplit(self.path).query):
                    if not admin:
                        return self.reply({"error":"Admin access required"},403)
                state=RENDER.status(admin and "detail" in parse_qs(urlsplit(self.path).query))
                state["h3"]=state["h3"] and sc.provider=="host" and not sc.readonly
                if not state["h3"]:
                    state["h3State"]="offline"
                state["ltx"]=state["ltx"] and sc.provider=="host" and not sc.shared and not sc.readonly
                state["ideogram"]=state["ideogram"] and sc.provider=="host" and not sc.readonly and not sc.shared
                return self.reply(state)
            state=dict(ideogram=transform_available(),online=queue.online(STORE),configured=(queue.spool(STORE)/"configured").is_file())
            if sc.operator:
                with LOCK:
                    state["activeAcrossStudios"]=sum(j["status"] in ACTIVE for j in JOBS.values())
            return self.reply(state)
        if route == "/api/storage":
            if sc.provider=="host" and not sc.shared and not sc.readonly:
                cfg=collect_art.preferences(STORE,sc)
                with LOCK:
                    jobs=[j for j in JOBS.values() if sc.owns(j)]
                    return self.reply(dict(fields="Personal studio",archives=[],count=len(jobs),
                        images=sum(len(j["images"]) for j in jobs),collection=cfg["collection"],
                        curiosities="~/Curiosities" if cfg["library"] else None))
            if not sc.operator or sc.shared:
                return self.reply(dict(fields="Shared studio" if sc.shared else "Personal studio",archives=[],
                    curiosities="Personal library" if sc.library().get("curiosities") else None,collection=collect_art.PROJECT))
            return self.reply(dict(fields=str(STORE.output),archives=[str(p) for p in STORE.roots if p!=STORE.output],
                curiosities=CONFIGURATION.get("curiosities"),collection=CONFIGURATION.get("collection",collect_art.PROJECT)))
        if route == "/api/print":
            return self.reply(dict(defaults=printroom.DEFAULTS,axes=printroom.AXES,palettes=printroom.PALETTES))
        if route == "/api/geometry":
            try:
                q=parse_qs(urlsplit(self.path).query)
                g=json.loads(q["plate"][0])
                colors=None
                if "colors" in q:
                    colors=printroom.validate(dict(plate=g,palette="Custom",colors=json.loads(q["colors"][0])))["colors"]
                plate=geometry.plate(g,256 if q.get("thumb")==["1"] else 768,
                                     material=q.get("material")==["1"],colors=colors)
            except (ValueError,TypeError,KeyError) as e:
                return self.reply({"error":str(e)},400)
            self.send_response(200)
            self.send_header("Content-Type","image/png")
            self.send_header("Content-Length",str(len(plate)))
            self.end_headers()
            if self.command!="HEAD":
                try:
                    self.wfile.write(plate)
                except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
                    pass  # A newer preview superseded this image.
            return
        if route == "/api/favorites":
            if sc.provider!="host" or sc.shared or sc.readonly or self.path!=route:
                return self.reply(dict(error="Open your personal studio."),403)
            try:
                with LOCK:
                    rows=workbench.favorites(STORE,sc,dict(action="favorites"),JOBS,FILES)["items"]
                    picks=[]
                    for row in reversed(rows):
                        if row["user"]!=sc.user:
                            continue
                        ref=dict(run=row["run"],image=row["file"])
                        job=JOBS.get(row["run"],{})
                        picks.append(dict(run=row["run"],file=row["file"],hash=row["hash"],added=row["added"],
                                          title=job.get("displayName") or (job.get("story") or {}).get("title") or row["run"],
                                          url=page_url()+"?"+urlencode(ref)))
            except (OSError,ValueError,KeyError,TypeError):
                return self.reply(dict(error="Favorites unavailable."),503)
            return self.reply(picks)
        if route == "/api/ideas":
            if sc.shared or sc.readonly:
                return self.reply(dict(error="Open your personal studio."),403)
            with LOCK:
                items=workbench.studio_work(STORE,sc,dict(action="list"),JOBS,FILES)["items"]
            return self.reply([dict(title=i["label"] or i["title"],url=idea_url(i["id"]),updated=i["updated"],
                                    revision=i["revision"],previous=idea_url(i["previous"]) if i.get("previous") else None)
                               for i in items if i["tool"]=="idea" and not i.get("binned")])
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
                row.pop("_attempt",None)
                row.pop("_until",None)
                row["mine"]=sc.owns(row)
                row["canBin"]=not sc.readonly and row["mine"] and row["status"] not in ACTIVE and row["status"]!="importing" and STORE.folder(row["id"]).parent in (STORE.output,STORE.local)
                if not sc.operator and row.get("error"):
                    row["error"]="Generation failed. Ask the host to check the worker."
            return self.reply(data)
        path = Path(self.translate_path(self.path)).resolve()
        if path==HOME/"catalog.js":
            if sc.area=="owner":
                return self.send_bytes(catalog_path().read_bytes(),"text/javascript")
            rows=[x for x in FILES.copy().values() if x["k"]=="seedplates"]
            return self.send_bytes(("const studies="+json.dumps(dict(seedplates=rows))).encode(),"text/javascript")
        if not allowed(path) or not path.is_file():
            return self.send_error(404)
        if path.parent==HOME:
            if path.suffix==".html":
                config=dict(user=sc.user,shared=sc.shared,member=not sc.operator and sc.provider!="development",session=sc.session,readonly=sc.readonly,provider=sc.provider)
                if sc.provider=="host" and not sc.shared and not sc.readonly:
                    prefs=collect_art.preferences(STORE,sc)
                    config["preferences"]={k:prefs[k] for k in ("motion","count","target","steps","guidance","sampler")}
                if path.name == "geometry.html" and assistant_model(sc):
                    config["assistant"] = assistant_model(sc)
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


class StudioServer(ThreadingHTTPServer):
    # Tile requests and page assets arrive in bursts, especially with multiple tabs.
    request_queue_size = 128


if __name__ == "__main__":
    server = StudioServer(("127.0.0.1",8191), Handler)
    if not catalog_path().exists():
        raise SystemExit("Missing field catalog. For a new library run scripts/init_studio.py. For an existing one restore the catalog.")
    load()
    for x in sharing.starters(STORE):
        FILES[x["file"]]=dict(x,k="seedplates")
    if studios.NAS:
        members=StudioServer(("127.0.0.1",8192), Handler)
        members.members=True
        threading.Thread(target=members.serve_forever,daemon=True).start()
    print(f"Field ready at http://{HOST}/", flush=True)
    server.serve_forever()
