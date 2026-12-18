"""Optional workstation renderer. A trusted operator adapter handles machine access."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback

from render_pool import submit, stage, append_image

import field_queue as queue
from storage import STORE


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
