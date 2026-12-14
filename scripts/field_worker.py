"""Independent local SDXL worker. No browser sessions or HTTP listener."""
import base64
import copy
import json
from pathlib import Path
import subprocess
import socket
import threading
import time
import traceback
from types import SimpleNamespace

from PIL import Image
import composition as comp
import field_queue as queue
from field_spec import cells, prompt_source, PLATE_AXES
import geometry
import round_two as lab
from storage import STORE, FIELD_ID
from sweep import ROOT, RUNTIME, FORGE, api, graph as text_graph, save_json, sha256

WORKER = socket.gethostname().lower()+"-sdxl"


def source(ref):
    # Read only this branch's ancestry. Never fetch from an address supplied by a client.
    parts=ref.split("/")
    if parts[:3]==["..","runs","fields"] and FIELD_ID.fullmatch(parts[3]):
        rows=queue.read(STORE,parts[3])["images"]
    elif ref.startswith("../runs/fields/seedplates/"):
        rows=json.loads((STORE.folder("seedplates")/"catalog.json").read_text(encoding="utf8"))
    else:
        data=(STORE.project/"field-guide/catalog.js").read_text(encoding="utf8")
        catalog=json.loads(data.removeprefix("const studies="))
        rows=[dict(x,k=k) for k,items in catalog.items() if isinstance(items,list) for x in items]
    return next(x for x in rows if x["file"]==ref)


def prepare(x):
    src = STORE.media(x["file"])
    if sha256(src) != x["hash"]:
        raise ValueError("Parent PNG has changed.")
    if x.get("starter") or x.get("snapshot"):
        runtime_info()
        return None, {}
    if x.get("imported"):
        # Only use the ancestor's runtime check. Never send its graph to the edit.
        parent = queue.read(STORE,x["k"])
        origin = source(parent["parent"])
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
            staged = RUNTIME / "input" / graph[node]["inputs"]["image"]
            if staged.read_bytes() != base64.b64decode(data["context"][key]):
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
            submit_sha256=sha256(Path(lab.__file__)), resolution=768, worker=WORKER)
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
            x=source(j["parent"])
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
        for i,v in enumerate(cells(j)):
            while queue.read(STORE,j["id"])["status"]=="running":
                q=api("queue")
                if not q["queue_running"] and not q["queue_pending"]:
                    break
                time.sleep(2)
            if queue.read(STORE,j["id"])["status"]!="running":
                break
            result=generate(j,x,graph,ctx,i,v,mask)
            queue.record(STORE,j["id"],image=result)
        queue.record(STORE,j["id"],finish=True)
    except Exception as exc:
        traceback.print_exc()
        queue.record(STORE,j["id"],error=f"{type(exc).__name__}: {exc}. Check worker and receipts before retrying.")


def serve_queue(shutdown=None, ready=None):
    shutdown=shutdown or threading.Event()
    if not (RUNTIME/"main.py").is_file() or not (FORGE/lab.MODEL).is_file():
        raise ValueError("Missing ComfyUI or SDXL checkpoint. See AGENTS.md.")
    with queue.exclusive(STORE,"renderer",False):
        queue.recover(STORE)
        (queue.spool(STORE)/"configured").touch()
        print("SDXL worker ready",flush=True)
        if ready:
            ready.set()
        while not shutdown.is_set():
            if not queue.pending(STORE):
                shutdown.wait(.5)
                continue
            try:
                # A sleeping or restarting ComfyUI must not exhaust waiting jobs.
                state=api("queue")
            except (OSError,ValueError):
                shutdown.wait(5)
                continue
            if state["queue_running"] or state["queue_pending"]:
                shutdown.wait(2)
                continue
            j=queue.claim(STORE,WORKER)
            if j:
                print("Rendering",j["id"],flush=True)
                work(j)
                print(j["id"],queue.read(STORE,j["id"])["status"],flush=True)


if __name__=="__main__":
    serve_queue()
