"""Optional workstation renderer. A trusted operator adapter handles machine access."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import time
import traceback
import uuid

from PIL import Image

import field_queue as queue
from storage import STORE
from sweep import save_json, sha256

MODEL = "Ideogram 4.6 dev"
LIMIT = 8


def submit(store, studio, source, request, preview, remember):
    allowed = {"mode", "url", "file", "hash", "instructions", "sequence", "copies", "seed", "reference", "name"}
    if set(request) - allowed or ("url" in request and ("file" in request or "hash" in request)):
        raise ValueError("Unexpected transform options.")
    parent = source(request.get("url", request))
    ref = source(request["reference"]) if "reference" in request else None
    if not parent or ("reference" in request and (not ref or ref["file"] == parent["file"])):
        raise ValueError("Choose a source and, optionally, a different reference image.")
    lines = request.get("instructions")
    copies = request.get("copies", 1)
    sequence = request.get("sequence", False)
    if (not isinstance(lines, list) or not 1 <= len(lines) <= LIMIT or
            any(not isinstance(s, str) or not 1 <= len(s.strip()) <= 1200 for s in lines)):
        raise ValueError("Describe 1 to 8 edits, each up to 1200 characters.")
    if (type(sequence) is not bool or type(copies) is not int or not 1 <= copies <= LIMIT or
            (copies > 1 and (len(lines) != 1 or sequence))):
        raise ValueError("Use copies with one independent instruction only.")
    seed = request.get("seed")
    if seed is not None and (type(seed) is not int or not 0 <= seed <= 2**32 - LIMIT):
        raise ValueError("Choose a non-negative 32-bit seed with room for 8 variations.")
    name = request.get("name", lines[0].strip()[:60])
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
        raise ValueError("Use a name of up to 100 characters.")
    lines = [s.strip() for s in lines] * copies
    plan = dict(parent=parent["file"], hash=parent["hash"], model=MODEL, count=len(lines),
                instructions=lines, sequence=sequence, reference=ref and ref["file"], seed=seed)
    if preview:
        return plan
    seed = secrets.randbelow(2**31) if seed is None else seed
    defaults = parent.get("branchDefaults", parent["params"])
    base = {k: defaults[k] for k in ("seed", "steps", "cfg", "scheduler", "sampler_name")}
    key = "field-" + uuid.uuid4().hex[:12]
    now = datetime.now(timezone.utc).isoformat()
    story = dict(title=name.strip(), provider=MODEL, date=now[:10], request=lines[0],
                 decision="Each edit uses the previous result." if sequence else "Each edit starts from the original image.",
                 editPrompt="\n".join(lines), branchPrompt=parent.get("prompt", ""))
    values = [str(i+1)+" · "+line[:60] for i, line in enumerate(lines)]
    job = dict(**studio.stamp(), id=key, renderer="ideogram", mode="import", story=story,
               axis="edit", values=values, rowAxis=None, rowValues=[], parent=parent["file"],
               parentHash=parent["hash"], parentRun=parent["k"], created=now, status="queued",
               displayName=name.strip(), images=[], instructions=lines, sequence=sequence,
               reference=ref and dict(file=ref["file"], hash=ref["hash"]), branchDefaults=base,
               seeds=[seed+i if copies > 1 else seed for i in range(len(lines))])
    folder = store.create(key)
    for part in ("images", "metadata", "inputs"):
        (folder / part).mkdir()
    for image, filename in [(parent,"source.png"),(ref,"reference.png")]:
        if image:
            target = folder / "inputs" / filename
            shutil.copyfile(store.media(image["file"]), target)
            if sha256(target) != image["hash"]:
                raise ValueError("The input changed. Reload the field.")
    with queue.exclusive(store):
        queue.persist(store, job)
        (queue.spool(store)/(key+".ideogram")).touch()
    remember(job)
    return dict(id=key, url=studio.origin+"/diffusion-experiments/field-guide/field.html?run="+key)


def stage(folder, job):
    cells = {}
    for i, line in enumerate(job["instructions"]):
        refs = [f"edit{i-1}.png" if job["sequence"] and i else "source.png"]
        if job["reference"]:
            refs.append("reference.png")
        cells[f"edit{i}"] = dict(seed=job["seeds"][i], references=refs, caption=line)
    save_json(folder / "jobs.json", cells)
    return cells


def append_image(store, job, folder, cells):
    i = len(job["images"])
    key = f"edit{i}"
    png = folder / (key + ".png")
    receipt = json.loads((folder / (key + ".json")).read_bytes())
    if (receipt["job"] != cells[key] or receipt["sha256"] != sha256(png) or
            receipt["sources"] != [sha256(folder / f) for f in cells[key]["references"]]):
        raise ValueError("Render receipt mismatch")
    source, digest = job["parent"], job["parentHash"]
    if i and job["sequence"]:
        prior = job["images"][-1]
        source, digest = prior["file"], prior["hash"]
    if receipt["sources"][0] != digest:
        raise ValueError("Edit parent mismatch")
    path = store.folder(job["id"])
    prefix = "../runs/fields/" + job["id"]
    filename = f"{i:03}"
    dst = path / "images" / (filename+".png")
    with Image.open(png) as im:
        if im.format != "PNG" or im.width*im.height > 4096*4096:
            raise ValueError("Invalid edit output")
        width, height = im.size
        im.thumbnail((320,320))
        im.convert("RGB").save(dst.with_suffix(".jpg"),quality=94)
    shutil.copyfile(png, dst)
    step = dict(title=job["values"][i], instruction=job["instructions"][i], source=source, sourceHash=digest)
    entry = dict(k=job["id"], file=f"{prefix}/images/{filename}.png", thumb=f"{prefix}/images/{filename}.jpg",
                 meta=f"{prefix}/metadata/{filename}.json", hash=receipt["sha256"], model=MODEL,
                 prompt=job["story"]["branchPrompt"] or step["instruction"], imported=True, editStep=step,
                 branchDefaults=job["branchDefaults"], params=dict(width=width,height=height,seed=receipt["seed"],steps=12))
    if job["reference"]:
        entry["aux"] = prefix+"/inputs/reference.png"
    receipt.update(source=source, source_sha256=digest)
    save_json(path / "metadata" / (filename+".json"), dict(receipt=receipt,story=job["story"],asset=entry,
              originalRef=f"{prefix}/inputs/{key}.png"))
    queue.record(store,job["id"],image=entry)


def process(store, adapter, job):
    key = job["id"]
    folder = store.folder(key) / "inputs"
    cells = stage(folder, job)
    command = [sys.executable, str(adapter), str(folder)]
    assignment = folder / "assignment.json"
    if not assignment.exists():
        if job["status"] == "stopping":
            queue.record(store,key,finish=True)
            return
        result = subprocess.run(command,timeout=180,check=False)
        if result.returncode == 75:  # No admitted device. Retry without a claim.
            return
        result.check_returncode()
    with queue.exclusive(store):
        current = queue.read(store,key)
        host=json.loads(assignment.read_bytes())["host"]
        if current.get("worker") != host:
            current["worker"]=host
            queue.persist(store,current)
    options = ["--fetch"]
    if current["status"] == "stopping":
        options.append("--stop")
    result = subprocess.run(command+options,timeout=180,check=False)
    if result.returncode not in (0, 3):
        result.check_returncode()
    while len(current["images"]) < len(cells) and (folder/f"edit{len(current['images'])}.json").exists():
        append_image(store,current,folder,cells)
        current = queue.read(store,key)
    if len(current["images"]) == len(cells) or (result.returncode == 3 and current["status"]=="stopping"):
        queue.record(store,key,finish=True)
    elif result.returncode == 3:
        queue.record(store,key,error="The render ended early. Your completed edits are still available.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter", type=Path, required=True)
    adapter = parser.parse_args().adapter.resolve(strict=True)
    with queue.exclusive(STORE,"ideogram",False):
        spool=queue.spool(STORE)
        for path in STORE.manifests():
            job=queue.read(STORE,path.parent.name)
            if job.get("renderer")=="ideogram" and job["status"] in queue.ACTIVE:
                (spool/(job["id"]+".ideogram")).touch()
        while True:
            try:
                jobs=[]
                for path in spool.glob("field-*.ideogram"):
                    with queue.exclusive(STORE):
                        if not (STORE.folder(path.stem)/"field.json").is_file():
                            continue
                        job=queue.read(STORE,path.stem)
                        if job.get("renderer")=="ideogram" and job["status"] in queue.ACTIVE:
                            jobs.append(job)
                        else:
                            path.unlink(missing_ok=True)
                for job in sorted(jobs,key=lambda j:j["created"]):
                    key=job["id"]
                    if job["status"]=="queued":
                        if any(j["status"]!="queued" and not (STORE.folder(j["id"])/"inputs/assignment.json").exists() for j in jobs):
                            continue
                        with queue.exclusive(STORE):
                            job=queue.read(STORE,key)
                            if job["status"]!="queued":
                                continue
                            job.update(status="running",worker="Waiting for an available Spark")
                            queue.persist(STORE,job)
                    try:
                        process(STORE,adapter,job)
                    except (ValueError,KeyError,subprocess.SubprocessError,OSError):
                        traceback.print_exc()
                        queue.record(STORE,key,error="Unable to finish this edit. Check the worker and receipts before retrying.")
            except OSError:
                traceback.print_exc()
            time.sleep(6)


if __name__=="__main__":
    main()
