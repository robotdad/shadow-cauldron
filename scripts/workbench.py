"""Private unfinished studies and reversible field removal."""
import hashlib
import json
import re
import shutil
import uuid
from datetime import datetime, timezone
from storage import FIELD_ID
from field_queue import ACTIVE, read, persist

TOOLS = {"motion","design","prompt","variations","print","drawing","recipe","patterns","colors"}


def now():
    return datetime.now(timezone.utc).isoformat()


def drafts(store):
    for path in (store.local/"work").glob("*.json"):
        yield json.loads(path.read_text(encoding="utf8"))


def favorites(store, sc, data, jobs, files):
    """One atomic index per studio. The caller serializes changes under LOCK."""
    if sc.provider != "host" or sc.readonly:
        raise ValueError("Sign in to manage favorites.")
    directory = store.local / "favorites"
    path = directory / (hashlib.sha256(sc.area.encode()).hexdigest() + ".json")
    rows = json.loads(path.read_text(encoding="utf8")) if path.exists() else []

    def visible(row):
        if not isinstance(row, dict) or not isinstance(row.get("file"), str):
            return False
        x = files.get(row["file"])
        if not x or x["hash"] != row["hash"]:
            return False
        job = jobs.get(x["k"])
        return x["k"] == "seedplates" or (job and sc.sees(job) and not job.get("binned"))

    if data["action"] == "favorite":
        if "collection" in data or type(data.get("on")) is not bool:
            raise ValueError("Choose whether to star the image.")
        items = data["items"]
        if not isinstance(items, list) or not 1 <= len(items) <= 2000:
            raise ValueError("Select up to 2000 images.")
        refs = {(x["file"], x["hash"]) for x in items if visible(x)}
        if len(refs) != len(items):
            raise ValueError("Select distinct, available images from this studio.")
        def mine(row):
            return (row["user"] == sc.user and not row.get("collection")
                    and (row["file"], row["hash"]) in refs)
        if data["on"]:
            present = {row["file"] for row in rows if mine(row)}
            rows.extend(dict(file=x["file"], hash=x["hash"], user=sc.user,
                             collection="", added=now()) for x in items if x["file"] not in present)
        else:
            rows = [row for row in rows if not mine(row)]
        directory.mkdir(exist_ok=True, parents=True)
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(rows, allow_nan=False), encoding="utf8")
        temp.replace(path)
    return dict(items=[dict(row, run=files[row["file"]]["k"]) for row in rows if not row.get("collection") and visible(row)])


def studio_work(store, sc, data, jobs, files, *, idea_source=None):
    # Caller holds the catalog lock. Authors never supply a storage path or ownership.
    if sc.readonly:
        raise ValueError("Read-only studio.")
    action=data["action"]
    if action in ("favorite", "favorites"):
        return favorites(store, sc, data, jobs, files)
    if action=="list":
        rows=[{k:v for k,v in item.items() if k!="state"} for item in drafts(store) if sc.owns(item)]
        return dict(items=sorted(rows,key=lambda row:row["updated"],reverse=True))
    key=data["id"]
    if action in ("renameField","binField","restoreField","deleteField"):
        if not FIELD_ID.fullmatch(key) or key not in jobs:
            raise ValueError("Unknown field.")
        j=jobs[key]
        folder=store.folder(key)
        if (not sc.owns(j) or j["status"] in ACTIVE or j["status"]=="importing" or folder.parent not in (store.local,store.output)
                or folder.resolve()!=folder or folder.name!=key):
            raise ValueError("Only the creator can change a finished field in writable storage.")
        if action=="deleteField":
            if not j.get("binned") or data.get("confirm")!=j["binned"]:
                raise ValueError("Review this field in the bin first.")
            if j.get("mode")=="import":
                raise ValueError("Imported source artwork is protected. Leave it in the bin or restore it.")
            if any(child.get("parentRun")==key for child in jobs.values()):
                raise ValueError("Another field uses this one. Its source will stay in the bin.")
            refs={x["file"] for x in j["images"]}
            linked=any(d.get("file") in refs for d in drafts(store))
            if linked or any(json.loads(p.read_text(encoding="utf8")).get("file") in refs
                             for p in (store.local/"drafts").glob("*.json")):
                raise ValueError("A saved draft uses this field. Its source will stay in the bin.")
            if read(store,key)!=j:
                raise ValueError("The field changed. Reload before deleting.")
            # Detach the exact, checked directory before removing files. No recursive
            # operation ever receives a client path or follows a linked field root.
            detached=folder.with_name(".deleting-"+uuid.uuid4().hex)
            folder.rename(detached)
            jobs.pop(key)
            store.locations.pop(key,None)
            for ref in refs:
                files.pop(ref,None)
            shutil.rmtree(detached)
        else:
            updated=dict(j)
            if action=="renameField":
                if j.get("binned"):
                    raise ValueError("Restore this field before renaming it.")
                if data.get("previous","")!=j.get("displayName",""):
                    raise ValueError("The name changed. Reload before renaming.")
                if not isinstance(data.get("name"),str) or len(data["name"])>100:
                    raise ValueError("Use a field name of up to 100 characters.")
                name=" ".join(data["name"].split())
                if name:
                    updated["displayName"]=name
                else:
                    updated.pop("displayName",None)
            elif action=="binField":
                updated.setdefault("binned",now())
            else:
                updated.pop("binned",None)
            if read(store,key)!=j:
                raise ValueError("The field changed. Reload before changing it.")
            persist(store,updated)
            jobs[key]=updated
        return dict(ok=True)
    if not re.fullmatch("[a-f0-9]{32}",key):
        raise ValueError("Invalid study ID.")
    directory=store.local/"work"
    path=directory/(key+".json")
    item=json.loads(path.read_text(encoding="utf8")) if path.exists() else None
    if item is not None and not sc.owns(item):
        raise ValueError("Unknown study.")
    if item is None and action!="save":
        raise ValueError("Unknown study.")
    if action=="open":
        return item
    if data.get("version")!=(item or {}).get("version",0):
        raise ValueError("This study changed elsewhere. Save a copy to keep these edits.")
    if action=="save":
        new_idea=idea_source is not None
        if (item and item["tool"]=="idea") or (new_idea and item):
            raise ValueError("Save a new idea to keep the previous version.")
        label=(item or {}).get('label','')
        if item and item.get("binned"):
            raise ValueError("Restore this study first.")
        state=data["state"]
        if not isinstance(state,dict) or data["tool"] not in ({"idea"} if new_idea else TOOLS):
            raise ValueError("Invalid study.")
        ref=data.get("file")
        if ref and (ref not in files or not sc.sees(jobs.get(files[ref]["k"],{})) and files[ref]["k"]!="seedplates"):
            raise ValueError("Unknown source.")
        item=dict(**sc.stamp(),id=key,tool=data["tool"],file=ref,state=state,
                  title=str(data["title"])[:100],label=label,version=data["version"])
        if new_idea:
            item.update(revision=idea_source.get("revision",0)+1,previous=idea_source.get("id"))
    elif action=="rename" and not item.get('binned'):
        item['label']=str(data['label']).strip()[:100]
    elif action=="bin":
        item["binned"]=now()
    elif action=="restore":
        item.pop("binned",None)
    elif action=="delete" and item.get("binned") and data.get("confirm")==item["binned"]:
        path.unlink()
        return dict(ok=True)
    else:
        raise ValueError("Unknown study action.")
    item.update(updated=now(),version=item["version"]+1)
    directory.mkdir(exist_ok=True,parents=True)
    temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(item,ensure_ascii=False,allow_nan=False),encoding="utf8")
    temp.replace(path)
    return dict(version=item["version"])
