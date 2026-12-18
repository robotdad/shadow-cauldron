"""Explicit, local-only Curiosities saves for known studio assets."""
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
