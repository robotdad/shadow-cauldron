"""Single-host handoff. Manifests are authoritative, tickets are a rebuildable index."""
from contextlib import contextmanager
import errno
import json
import os
import time

from storage import FIELD_ID
from sweep import save_json

ACTIVE = {"queued","running","stopping"}


def spool(store):
    folder=store.local.parent/"worker"
    folder.mkdir(exist_ok=True,parents=True)
    return folder


@contextmanager
def exclusive(store, name="transition", wait=True):
    # The OS releases this lock even when a process is killed. Always local.
    with (spool(store)/(name+".lock")).open("a+b") as handle:
        handle.seek(0)
        deadline=time.monotonic()+10
        while True:
            try:
                if os.name=="nt":
                    import msvcrt
                    msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
                else:
                    import fcntl
                    fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
                break
            except OSError as exc:
                if exc.errno not in (errno.EACCES,errno.EAGAIN,errno.EDEADLK):
                    raise
                if not wait or time.monotonic()>deadline:
                    raise BlockingIOError("Another process holds the "+name+" lock") from exc
                time.sleep(.025)
        yield


def online(store,renderer="renderer"):
    try:
        with exclusive(store,renderer,False):
            return False
    except BlockingIOError:
        return True


def read(store,key):
    j=json.loads((store.folder(key)/"field.json").read_text(encoding="utf8"))
    if j["id"]!=key:
        raise ValueError("Field manifest and directory disagree")
    return j


def persist(store,j):
    path=store.folder(j["id"])/"field.json"
    temp=path.with_suffix(".tmp")
    save_json(temp,j)
    # Windows can briefly block replacement while another process reads a manifest.
    for attempt in range(8):
        try:
            os.replace(temp,path)
            return
        except PermissionError:
            if attempt==7:
                raise
            time.sleep(.025*(attempt+1))


def ticket(store,j):
    return spool(store)/(j["id"]+".pending")


def enqueue(store,j):
    with exclusive(store):
        ticket(store,j).touch()
        persist(store,j)


def pending(store):
    return [p.stem for p in spool(store).glob("*.pending") if FIELD_ID.fullmatch(p.stem)]


def recover(store):
    # Only called while holding the renderer lock. A web restart cannot revoke a job.
    with exclusive(store):
        for path in store.manifests():
            j=read(store,path.parent.name)
            if j.get("renderer")=="ideogram" or j["status"] not in ACTIVE:
                continue
            if j["status"]=="queued" and j.get("queueVersion")==1 and not j["images"]:
                ticket(store,j).touch()
            else:
                j.update(status="interrupted",error="Check Comfy history and receipts before retrying.")
                persist(store,j)


def claim(store,worker):
    with exclusive(store):
        jobs=[]
        for key in pending(store):
            try:
                j=read(store,key)
            except FileNotFoundError:
                # Fail closed if storage has gone away.
                if not store.folder(key).is_dir():
                    raise
                ticket(store,{"id":key}).unlink(missing_ok=True)
                continue
            if j["status"]!="queued":
                ticket(store,j).unlink(missing_ok=True)
                continue
            if j.get("queueVersion")!=1 or j["images"]:
                raise ValueError("Unexpected queued field format")
            jobs.append(j)
        if not jobs:
            return None
        j=min(jobs,key=lambda row:row["created"])
        j.update(status="running",worker=worker)
        persist(store,j)
        ticket(store,j).unlink(missing_ok=True)
        return j


def cancel(store,key,queued_only=False):
    with exclusive(store):
        j=read(store,key)
        if queued_only and j["status"]!="queued":
            raise ValueError("This field has already started. Use Stop after current.")
        if j["status"]=="queued":
            j.update(status="cancelled")
        elif j["status"]=="running":
            j.update(status="stopping")
        persist(store,j)
        if j["status"]=="cancelled":
            ticket(store,j).unlink(missing_ok=True)
        return j


def record(store,key,*,image=None,finish=False,error=None):
    with exclusive(store):
        j=read(store,key)
        if j["status"] not in ("running","stopping"):
            raise ValueError("Field no longer claimed")
        if image is not None:
            j["images"].append(image)
        if error is not None:
            j.update(status="failed",error=error)
        elif finish:
            count=len(j["values"])*len(j.get("rowValues") or [None])
            j["status"]="complete" if len(j["images"])==count else "stopped"
        persist(store,j)
        return j
