"""Hosted, pull-only field coordinator. No ComfyUI access or remote shell."""
import base64
import hashlib
import hmac
import io
import json
import math
import re
import secrets
import time

from dataclasses import replace
from PIL import Image, ImageOps, ImageChops, ImageFilter
import field_queue as queue
from field_spec import MODEL, cells
from datetime import datetime, timezone
import shutil
import uuid
from sweep import save_json, sha256

DIGEST = "e6bb9ea85bbf7bf6478a7c6d18b71246f22e95d41bcdd80ed40aa212c33cfeff"
TTL = 120
NAME = re.compile(r"[a-z][a-z0-9-]{0,31}")
MODES = {"prompt", "seed", "evolve", "compose", "replay"}


def require(ok):
    if not ok:
        raise ValueError("Invalid worker request")


def digest(data):
    return hashlib.sha256(data).hexdigest()


EDIT_MODEL = "Ideogram 4.6 dev"
EDIT_LIMIT = 8


def selection(request, size):
    """An alpha drawing, white where edits are permitted. Feather only inward."""
    if "selection" not in request:
        return None
    try:
        data = base64.b64decode(request["selection"], validate=True)
        with Image.open(io.BytesIO(data),formats=["PNG"]) as drawing:
            if drawing.size != size or "A" not in drawing.getbands():
                raise ValueError("Selection must match the original.")
            mask = drawing.getchannel("A")
    except (OSError, TypeError, ValueError) as exc:
        raise ValueError("Redraw the selection on the original.") from exc
    if not mask.getbbox():
        raise ValueError("Paint a region or clear the selection.")
    radius = request.get("feather", 0)
    if type(radius) is not int or not 0 <= radius <= 24:
        raise ValueError("Choose an edge softness of 0 to 24 pixels.")
    if radius:
        mask = ImageChops.darker(mask, mask.filter(ImageFilter.GaussianBlur(radius)))
    return mask


def submit(store, studio, source, request, preview, remember):
    allowed = {"mode", "url", "file", "hash", "instructions", "sequence", "copies", "seed", "reference", "name"}
    design = request.get("mode") == "design"
    if design:
        if studio.provider != "host" or studio.readonly:
            raise ValueError("Open a writable hosted studio.")
        allowed = {"mode", "file", "hash", "url", "prompt", "selection", "feather", "seed", "name"}
        if set(request) - allowed:
            raise ValueError("Unexpected Design option.")
        allowed.add("instructions")
        request = dict(request, instructions=[request.get("prompt")])
    if set(request) - allowed or ("url" in request and ("file" in request or "hash" in request)):
        raise ValueError("Unexpected transform options.")
    parent = source(request.get("url", request))
    ref = source(request["reference"]) if "reference" in request else None
    if not parent or ("reference" in request and (not ref or ref["file"] == parent["file"])):
        raise ValueError("Choose a source and, optionally, a different reference image.")
    lines = request.get("instructions")
    copies = request.get("copies", 1)
    sequence = request.get("sequence", False)
    if (not isinstance(lines, list) or not 1 <= len(lines) <= EDIT_LIMIT or
            any(not isinstance(s, str) or not 1 <= len(s.strip()) <= 1200 for s in lines)):
        raise ValueError("Describe 1 to 8 edits, each up to 1200 characters.")
    if (type(sequence) is not bool or type(copies) is not int or not 1 <= copies <= EDIT_LIMIT or
            (copies > 1 and (len(lines) != 1 or sequence))):
        raise ValueError("Use copies with one independent instruction only.")
    seed = request.get("seed")
    if seed is not None and (type(seed) is not int or not 0 <= seed <= 2**32 - EDIT_LIMIT):
        raise ValueError("Choose a non-negative 32-bit seed with room for 8 variations.")
    name = request.get("name", lines[0].strip()[:60])
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
        raise ValueError("Use a name of up to 100 characters.")
    lines = [s.strip() for s in lines] * copies
    plan = dict(parent=parent["file"], hash=parent["hash"], model=EDIT_MODEL, count=len(lines),
                instructions=lines, sequence=sequence, reference=ref and ref["file"], seed=seed)
    if studio.provider == "host":
        for image in (parent,ref):
            if image:
                path = store.media(image["file"])
                with Image.open(path) as im:
                    if (im.format != "PNG" or min(im.size)<256 or max(im.size)>1536 or
                            path.stat().st_size > 12*1024*1024):
                        raise ValueError("Choose a PNG with sides between 256 and 1536 pixels, up to 12 MB.")
    mask = None
    if design:
        with Image.open(store.media(parent["file"])) as im:
            mask = selection(request, im.size)
        plan["design"] = dict(region=mask.getbbox() if mask else None, destination="personal")
    if preview:
        return plan
    seed = secrets.randbelow(2**31) if seed is None else seed
    defaults = parent.get("branchDefaults", parent["params"])
    base = {k:defaults.get(k,v) for k,v in dict(seed=seed,steps=24,cfg=5,scheduler="normal",sampler_name="euler").items()}
    key = "field-" + uuid.uuid4().hex[:12]
    now = datetime.now(timezone.utc).isoformat()
    story = dict(title=name.strip(), provider=EDIT_MODEL, date=now[:10], request=lines[0],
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
    if design:
        job.update(replace(studio, shared=False).stamp())
        job["design"] = dict(tool="Image Design", selection=None, feather=0)
        if studio.shared:
            job.update(sharedDesignSource=parent["file"], parentRun=None, parent=None)
        story.update(provider="Image Design · "+EDIT_MODEL,
                     decision="Full image edit. The original is preserved.")
        if mask:
            target = folder / "inputs/selection.png"
            mask.save(target)
            job["design"].update(selection=sha256(target), feather=request.get("feather",0))
            story["decision"]="Ideogram proposed a full edit. Image Design saved a revision with changes confined to the selection."
    elif studio.shared:
        raise ValueError("Open a personal studio to transform.")
    with queue.exclusive(store):
        queue.persist(store, job)
        if studio.provider != "host":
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
    source, digest = job["parent"] or job.get("sharedDesignSource"), job["parentHash"]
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
                 meta=f"{prefix}/metadata/{filename}.json", hash=receipt["sha256"], model=EDIT_MODEL,
                 prompt=job["story"]["branchPrompt"] or step["instruction"], imported=True, editStep=step,
                 branchDefaults=job["branchDefaults"], params=dict(width=width,height=height,seed=receipt["seed"],steps=12))
    if job.get("design"):
        entry["design"] = receipt["design"]
        if job["design"]["selection"]:
            entry["selection"] = prefix+"/inputs/selection.png"
    if job["reference"]:
        entry["aux"] = prefix+"/inputs/reference.png"
    receipt.update(source=source, source_sha256=digest)
    save_json(path / "metadata" / (filename+".json"), dict(receipt=receipt,story=job["story"],asset=entry,
              originalRef=f"{prefix}/inputs/{key}.png"))
    if job.get("worker"):
        entry["worker"] = job["worker"]
    return queue.record(store,job["id"],image=entry)


EDIT_REVISION = "3293483fef40536b15b2edbb9696ecb870432493"


def edit_recipe(path, job):
    inputs = path / "inputs"
    data = dict(id=job["id"], renderer="ideogram", edits=stage(inputs, job), inputs={})
    for label, expected in [("source",job["parentHash"]),("reference",(job["reference"] or {}).get("hash"))]:
        if expected:
            raw = (inputs / (label+".png")).read_bytes()
            require(digest(raw)==expected)
            data["inputs"][label] = dict(hash=expected, png=base64.b64encode(raw).decode())
    if job.get("design"):
        data["design"] = job["design"]
        if job["design"]["selection"]:
            raw = (inputs/"selection.png").read_bytes()
            require(digest(raw)==job["design"]["selection"])
            data["selection"] = base64.b64encode(raw).decode()
    return data


MOTION = "ltx-2.5-layout-v1"


H3 = "h3-flow-v1"
MOTION_RENDERERS = ("ltx","h3")
SPECIAL = ("ideogram", *MOTION_RENDERERS)


def h3_plan(count, transitions, loop):
    """56 opening frames, 51 new per continuation, 46 net for closure."""
    if not 2 <= count <= 5 or type(loop) is not bool:
        raise ValueError("H3 needs two to five guides and a loop choice.")
    if not isinstance(transitions,list) or len(transitions)!=count-1+int(loop):
        raise ValueError("Give each transition one direction, including the return if looping.")
    if any(not isinstance(s,str) or not 1<=len(s.strip())<=1200 or "\0" in s for s in transitions):
        raise ValueError("Describe each transition in 1–1200 characters.")
    return dict(revision=H3,loop=loop,transitions=[s.strip() for s in transitions],
                frames=56+51*(count-2)+46*loop,windows=[56]+[73]*(count-2)+[56]*loop,
                context=22,locked=10,crop="center",width=512,height=512)


def motion_submit(app, studio, data, preview):
    """Freeze verified inputs and backend-specific directions before releasing the browser."""
    guided="keyframes" in data
    renderer=data.get("renderer","ltx")
    if renderer not in MOTION_RENDERERS:
        raise ValueError("Choose LTX or H3.")
    h3=renderer=="h3"
    if h3 and not guided:
        raise ValueError("H3 requires image guides.")
    model="MiniMax H3" if h3 else "LTX 2.5"
    capability="h3" if h3 else ("keyframes" if guided else "ltx")
    if studio.provider!="host" or studio.readonly or not app.RENDER.status()[capability]:
        raise ValueError(f"Connect a compatible {model} worker.")
    allowed={"keyframes","destination"} if guided else {"run","reference"}
    allowed.add("renderer")
    allowed.update({"transitions","loop"} if h3 else {"prompt"})
    if set(data)-allowed-{"mode","seed","name","target"}:
        raise ValueError("Unknown motion option.")
    source_shared=studio.shared
    if guided:
        refs=data["keyframes"]
        if not isinstance(refs,list) or not 1<=len(refs)<=5:
            raise ValueError("Choose one to five images in playback order.")
        frames=[]
        for ref in refs:
            if isinstance(ref,str):
                x=app.resolve(ref).get("image")
            elif isinstance(ref,dict) and isinstance(ref.get("file"),str):
                x=app.image_for(ref["file"])
                if x and x["hash"]!=ref.get("hash"):
                    raise ValueError("Reopen the changed image.")
            else:
                x=None
            if not x or app.JOBS.get(x["k"],{}).get("binned"):
                raise ValueError("Choose an available image in this studio.")
            frames.append(x)
        image=frames[0]
        field=dict(id=image["k"],axis="Keyframes" if len(frames)>1 else "From a still")
        destination=data.get("destination","personal")
        if destination=="personal":
            studio=replace(studio,shared=False)
        elif destination!="shared" or not studio.shared:
            raise ValueError("Choose a valid destination.")
    else:
        if studio.shared:
            raise ValueError("Open your personal Compose field.")
        field=app.JOBS.get(data["run"])
        if not field or not studio.owns(field) or field.get("binned") or field["status"]!="complete" or field["mode"]!="compose":
            raise ValueError("Choose a completed Compose field in your personal studio.")
        frames=field["images"]
        if not 2<=len(frames)<=16 or field.get("rowAxis") or not all(x.get("aux") for x in frames):
            raise ValueError("Choose one row of 2–16 masked images.")
        ref=data["reference"]
        image=app.resolve(ref).get("image") if isinstance(ref,str) else app.image_for(ref["file"])
        if not image or (isinstance(ref,dict) and ref.get("hash")!=image["hash"]):
            raise ValueError("Choose an available reveal image.")
    flow=h3_plan(len(frames),data.get("transitions"),data.get("loop",False)) if h3 else None
    prompt="\n".join(flow["transitions"]) if h3 else data["prompt"]
    seed=data.get("seed",secrets.randbelow(2**31))
    name=data.get("name","Motion · "+field["axis"])
    target=data.get("target","auto")
    if (not isinstance(prompt,str) or not 1<=len(prompt.strip())<=(6004 if h3 else 1200) or "\0" in prompt or
            type(seed)!=int or not 0<=seed<2**31 or not isinstance(name,str) or not 1<=len(name.strip())<=100):
        raise ValueError("Check the prompt, field name or seed.")
    if target!="auto" and not any(w["name"]==target and w[capability] for w in app.RENDER.status(True)["workers"]):
        raise ValueError(f"Choose an online {model} worker.")
    plan=dict(count=len(frames),frames=8*(len(frames)-1)+1,fps=24,seed=seed,
              prompt=prompt.strip(),run=field["id"],reference=image["hash"],target=target)
    if h3:
        plan.update(kind="flow",sourceShared=source_shared,**flow)
    elif guided:
        plan.update(kind="keyframes",frames=57,sourceShared=source_shared,
                    positions=[round(i*7/max(1,len(frames)-1))*8 for i in range(len(frames))])
    if preview:
        return plan
    store=app.STORE
    key="field-"+uuid.uuid4().hex[:12]
    folder=store.create(key)
    for part in ("inputs","images","metadata"):
        (folder/part).mkdir()
    def read(file,expected=None,mode="RGB"):
        raw=store.media(file).read_bytes()
        if expected and digest(raw)!=expected:
            raise ValueError("A source image changed.")
        with Image.open(io.BytesIO(raw)) as im:
            return im.convert(mode).resize((512,512),Image.Resampling.LANCZOS)
    hashes={}
    if guided:
        for i,x in enumerate(frames):
            raw=store.media(x["file"]).read_bytes()
            if digest(raw)!=x["hash"]:
                raise ValueError("A source image changed.")
            file=f"guide{i}.png"
            with Image.open(io.BytesIO(raw)) as im:
                ImageOps.fit(im.convert("RGB"),(512,512),Image.Resampling.LANCZOS).save(folder/"inputs"/file)
            hashes[file]=sha256(folder/"inputs"/file)
        plan.update(hashes=hashes,source=image["hash"],images=[x["hash"] for x in frames],
                    sources=[x["file"] for x in frames])
    else:
        source=read(field["parent"],field["parentHash"])
        reveal=read(image["file"],image["hash"])
        hashes={}
        for i,x in enumerate(frames):
            matte=read(x["aux"],mode="L")
            for label,art in [("guide",Image.composite(reveal,source,matte)),("still",read(x["file"],x["hash"]))]:
                file=f"{label}{i}.png"
                art.save(folder/"inputs"/file)
                hashes[file]=sha256(folder/"inputs"/file)
        plan.update(hashes=hashes,source=field["parentHash"],images=[x["hash"] for x in frames])
    now=datetime.now(timezone.utc).isoformat()
    story=dict(title=name.strip(),provider=model,date=now[:10],request=prompt,
               decision="H3 with directed transitions." if h3 else "LTX distilled with ordered stills." if guided else "The exact reveal guides LTX. SDXL frames are shown alongside for comparison.",
               editPrompt=prompt,branchPrompt=prompt)
    job=dict(**studio.stamp(),id=key,created=now,mode="import",story=story,renderer=renderer,
             axis="motion",values=["Opening frame"],rowAxis=None,rowValues=[],displayName=story["title"],
             parentRun=field["id"],parent=frames[0]["file"],parentHash=frames[0]["hash"],target=target,
             reference=dict(file=image["file"],hash=image["hash"]),motion=plan,status="queued",images=[],
             branchDefaults={k:frames[0]["params"].get(k,v) for k,v in dict(seed=seed,steps=24,cfg=5,scheduler="normal",sampler_name="euler").items()})
    if source_shared and not studio.shared:
        job.update(parent=None,parentRun=None,parentHash=None)
    queue.persist(store,job)
    app.remember(job)
    url=app.page_url()
    if source_shared and not studio.shared:
        url=url.replace("/shared/","/",1)
    return dict(id=key,url=url+"?run="+key)


def motion_recipe(path,j):
    inputs={}
    for file,expected in j["motion"]["hashes"].items():
        require(re.fullmatch(r"(guide|still)[0-9]{1,2}\.png",file))
        raw=(path/"inputs"/file).read_bytes()
        require(digest(raw)==expected)
        inputs[file]=base64.b64encode(raw).decode()
    return dict(id=j["id"],renderer=j["renderer"],motion=j["motion"],inputs=inputs)


def motion_upload(store,j,d,raw):
    path=store.folder(j["id"])
    receipt=d["receipt"]
    require(receipt["job"]==j["motion"])
    with Image.open(io.BytesIO(raw)) as im:
        require(im.format=="PNG" and im.size==(512,512))
        im.thumbnail((320,320))
        im.convert("RGB").save(path/"images/000.jpg",quality=90)
    root=f"../runs/fields/{j['id']}"
    renderer=j["renderer"]
    guided=j["motion"].get("kind") in ("keyframes","flow")
    if renderer=="h3":
        require(receipt["revision"]==H3 and receipt["frames"]==j["motion"]["frames"]
                and receipt["fps"]==24 and receipt["hashes"]["poster"]==d["hash"])
    for stem in ((renderer,) if guided else ("compare","ltx")):
        clip=base64.b64decode(d[stem],validate=True)
        require(clip[4:8]==b"ftyp" and digest(clip)==receipt["hashes"][stem])
        (path/f"images/{stem}.mp4").write_bytes(clip)
    (path/"images/000.png").write_bytes(raw)
    entry=dict(k=j["id"],file=root+"/images/000.png",thumb=root+"/images/000.jpg",
               meta=root+"/metadata/000.json",hash=d["hash"],model=j["story"]["provider"],imported=True,
               comparison=root+"/images/compare.mp4",clip=root+f"/images/{renderer}.mp4",
               params=dict(width=512,height=512,seed=j["motion"]["seed"]),worker=j["worker"],
               prompt=j["motion"]["prompt"],branchDefaults=j["branchDefaults"])
    if guided:
        entry.pop("comparison")
    save_json(path/"metadata/000.json",dict(asset=entry,receipt=receipt,story=j["story"]))
    return queue.record(store,j["id"],image=entry)


class Pool:
    def __init__(self, app, config):
        self.app = app
        self.store = app.STORE
        self.config = config
        self.workers = {}
        self.samples = {}
        for name, key in config.items():
            require(NAME.fullmatch(name) and name != "auto" and re.fullmatch("[a-f0-9]{64}", key))
        require(len(set(config.values())) == len(config))

    def authorize(self, name, token):
        return bool(name in self.config and token and
                    hmac.compare_digest(self.config[name], digest(token.encode())))

    def jobs(self):
        return [j for j in self.app.JOBS.values() if j.get("_attempt") and
                j["status"] in ("running","stopping")]

    def expire(self):
        for j in self.jobs():
            if j["_until"] < time.time():
                j.update(status="interrupted", error="Worker lost. Inspect its receipts before retrying.")
                queue.persist(self.store,j)

    def status(self, detailed=False):
        with self.app.LOCK:
            self.expire()
            result = []
            h3_state = "offline"
            for name in self.config:
                w = self.workers.get(name, {})
                job = next((j for j in self.jobs() if j["worker"]==name), None)
                online = time.time()-w.get("seen",0) < 35
                state = "offline" if not online else "rendering" if job else w["state"]
                if w.get("h3"):
                    # Match dispatch eligibility. A heartbeat during a render is not a free slot.
                    if state == "standby" and not w["depth"]:
                        h3_state = "ready"
                    elif online and h3_state == "offline":
                        h3_state = "busy"
                    if not detailed:  # Keep dedicated workers out of the SDXL picker.
                        continue
                row = dict(name=name, state=state)
                if detailed:
                    row.update(h3=online and w.get("h3",False), keyframes=online and w.get("keyframes",False), ltx=online and w.get("ltx",False), ideogram=online and w.get("ideogram",False), seen=w.get("seen"), model="MiniMax H3" if w.get("h3") else MODEL if w.get("digest")==DIGEST else None,
                               geometry=w.get("lab",False), seconds=self.samples.get(name),
                               queue=w.get("depth"), job=job["id"] if job else None)
                result.append(row)
            available = any(w["ideogram"] and time.time()-w["seen"]<35 for w in self.workers.values())
            ltx=any(w["ltx"] and time.time()-w["seen"]<35 for w in self.workers.values())
            design=any(w.get("design") and time.time()-w["seen"]<35 for w in self.workers.values())
            return dict(h3=h3_state!="offline", h3State=h3_state,
                        design=design,keyframes=any(w.get("keyframes") and time.time()-w["seen"]<35 for w in self.workers.values()),ltx=ltx, ideogram=available, configured=bool(self.config), online=any(w["state"] in
                        ("ready","rendering","standby") for w in result if not w.get("h3")), workers=result)

    def pick(self,j):
        need_lab = j["mode"]=="seed" or (j["mode"]=="replay" and j.get("requiresLab"))
        busy = {row["worker"] for row in self.jobs()}
        if j.get("renderer") in SPECIAL:
            candidates = [(w["headroom"],n) for n,w in self.workers.items() if n not in busy
                          and time.time()-w["seen"]<35 and w[j["renderer"]]
                          and (not j.get("design") or w.get("design"))
                          and (j.get("motion",{}).get("kind")!="keyframes" or w.get("keyframes"))
                          and (j["renderer"]=="h3" or w["headroom"]>0)
                          and j.get("target","auto") in ("auto",n)
                          and w["state"]=="standby" and not w["depth"]]
            return max(candidates)[1] if candidates else None
        eligible = [(self.samples.get(n,20) + (45 if w["state"]=="standby" else 0),n)
                    for n,w in self.workers.items() if n not in busy
                    and j.get("target","auto") in ("auto",n) and time.time()-w["seen"] < 35
                    and w["state"] in ("ready","standby") and not w["depth"]
                    and w["digest"]==DIGEST and (not need_lab or w["lab"])]
        return min(eligible)[1] if eligible else None

    def poll(self,name,d):
        require(d.get("protocol")==1 and d["state"] in ("ready","busy","standby","unavailable"))
        require(type(d["depth"])==int and d["depth"]>=0)
        headroom=d.get("editGiB",0)
        require(type(headroom) in (int,float) and 0<=headroom<=65536)
        h3=d["digest"]==H3 and d.get("h3")==H3
        require(not h3 or not any(d.get(key) for key in ("ideogram","ltx","keyframes","lab")))
        self.workers[name] = dict(seen=time.time(),h3=h3,state=d["state"] if h3 or d["digest"]==DIGEST else "unavailable",
                                  design=d.get("design")==1 and d.get("ideogram")==EDIT_REVISION,
                                  keyframes=d.get("keyframes")==1 and d.get("ltx")==MOTION, ltx=d.get("ltx")==MOTION, ideogram=d.get("ideogram")==EDIT_REVISION, headroom=headroom,
                                  depth=d["depth"],digest=d["digest"],lab=d.get("lab") is True)
        if d.get("attempt"):
            j=self.app.JOBS.get(d["id"])
            if not j or j.get("_attempt")!=d["attempt"] or j.get("worker")!=name:
                return {"status":"lost"}
            if j["status"] in ("running","stopping"):
                j["_until"]=time.time()+TTL
                queue.persist(self.store,j)
            return {"status":j["status"]}
        if any(j["worker"]==name for j in self.jobs()):
            return {}
        for j in sorted((row for row in self.app.JOBS.values() if row["status"]=="queued"
                         and (row.get("mode") in MODES or row.get("renderer") in SPECIAL)),key=lambda row:row["created"]):
            if self.pick(j)!=name:
                continue
            if d["state"]=="standby" and j.get("renderer") not in SPECIAL:
                return {"wake":True}
            path=self.store.folder(j["id"])
            recipe={key:j[key] for key in ("id","mode","values","axis","rowValues","rowAxis",
                    "prompt","negative","base","mix","plate","denoise","parentHash","geometry") if key in j}
            if j["mode"]=="compose":
                recipe["mask"]=json.loads((path/"inputs/paint.json").read_text(encoding="utf8"))
            if j.get("renderer") in MOTION_RENDERERS:
                recipe=motion_recipe(path,j)
            elif j.get("renderer")=="ideogram":
                recipe=edit_recipe(path,j)
            elif j["parent"]:
                x=self.app.FILES[j["parent"]]
                require(x["hash"]==j["parentHash"])
                raw=self.store.media(x["file"]).read_bytes()
                require(digest(raw)==x["hash"])
                recipe["source"]={k:x[k] for k in ("file","params","branchDefaults","hash","prompt",
                                    "imported","starter","snapshot","plate") if k in x}
                recipe["png"]=base64.b64encode(raw).decode()
            attempt=secrets.token_hex(24)
            j.update(worker=name,status="running",_attempt=attempt,_until=time.time()+TTL)
            queue.persist(self.store,j)
            queue.ticket(self.store,j).unlink(missing_ok=True)
            return dict(recipe=recipe,attempt=attempt)
        return {}

    def upload(self,j,d):
        i=d["index"]
        require(type(i)==int and 0<=i<=len(j["images"]))
        if i<len(j["images"]):
            require(j["images"][i]["hash"]==d["hash"])
            return {"accepted":i}
        require(j["status"] in ("running","stopping"))
        changes=list(cells(j))
        require(i<len(changes))
        raw=base64.b64decode(d["png"],validate=True)
        require(digest(raw)==d["hash"])
        if j.get("renderer") in MOTION_RENDERERS:
            self.app.remember(motion_upload(self.store,j,d,raw))
            return {"accepted":i}
        if j.get("renderer")=="ideogram":
            folder=self.store.folder(j["id"])/"inputs"
            receipt=d["receipt"]
            require(receipt["revision"]==EDIT_REVISION and receipt["seed"]==j["seeds"][i]
                    and receipt["model"]=="ideogram-ai/Ideogram-4.6-dev"
                    and receipt["preset"]=="V4_6_TURBO_12" and receipt["snapback"] is True)
            with Image.open(io.BytesIO(raw)) as img, Image.open(folder/"source.png") as src:
                require(img.format=="PNG" and img.size==src.size)
                img.load()
            if j.get("design"):
                version=receipt["design"]
                require(version["tool"]=="Image Design" and version["sha256"]==digest(raw))
                require(version["original"]=="v1" and version["version"]=="v2")
                if j["design"]["selection"]:
                    require(sha256(folder/"selection.png")==j["design"]["selection"])
                    with Image.open(folder/"selection.png") as mask, Image.open(io.BytesIO(raw)) as result, Image.open(folder/"source.png") as before:
                        protected=mask.point(lambda n: 0 if n else 255)
                        diff=ImageChops.difference(result.convert("RGBA"),before.convert("RGBA"))
                        require(all(not ImageChops.multiply(channel,protected).getbbox() for channel in diff.split()))
            (folder/f"edit{i}.png").write_bytes(raw)
            save_json(folder/f"edit{i}.json",receipt)
            self.app.remember(append_image(self.store,j,folder,stage(folder,j)))
            return {"accepted":i}
        with Image.open(io.BytesIO(raw)) as img:
            require(img.format=="PNG" and img.size==(768,768))
            img.load()
            data=json.loads(img.info["experiment"])
            thumb=img.convert("RGB")
        ctx=data["context"]
        require(ctx["study"]==j["id"] and ctx["changes"]==changes[i] and
                ctx["parent_sha256"]==j["parentHash"] and data["runtime"]["checkpoint_sha256"]==DIGEST)
        seconds=float(d["seconds"])
        require(math.isfinite(seconds) and 0<=seconds<86400)
        receipt=d["receipt"]
        require(isinstance(receipt,str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,128}",receipt))
        path=self.store.folder(j["id"])
        root=f"../runs/fields/{j['id']}"
        idx=f"{i:03d}"
        aux=None
        if d.get("noise"):
            noise=base64.b64decode(d["noise"],validate=True)
            with Image.open(io.BytesIO(noise)) as im:
                require(im.format=="PNG" and max(im.size)<=1024)
                im.verify()
            (path/f"noise/{idx}.png").write_bytes(noise)
            aux=f"{root}/noise/{idx}.png"
        for key,label in (("source","source"),("mask","mask"),("plate","geometry")):
            if key+"_png_base64" in ctx:
                file=f"inputs/{label}-{idx}.png"
                payload=base64.b64decode(ctx[key+"_png_base64"],validate=True)
                with Image.open(io.BytesIO(payload)) as im:
                    require(im.format=="PNG" and max(im.size)<=1024)
                    im.verify()
                (path/file).write_bytes(payload)
                if key=="mask":
                    aux=root+"/"+file
        (path/f"images/{idx}.png").write_bytes(raw)
        thumb.thumbnail((320,320))
        thumb.save(path/f"images/{idx}.jpg",quality=90)
        meta=f"metadata/{idx}.json"
        save_json(path/meta,dict(context={k:v for k,v in ctx.items() if not k.endswith("_base64")},
                    runtime=data["runtime"], generation_graph=data["generation_graph"],
                    worker=j["worker"],prompt_id=receipt,seconds=seconds,sha256=d["hash"]))
        parent=self.app.FILES.get(j["parent"],{})
        x=dict(k=j["id"],params=ctx["parameters"],prompt=j.get("prompt",parent.get("prompt","")),
               model=MODEL,file=f"{root}/images/{idx}.png",thumb=f"{root}/images/{idx}.jpg",
               meta=root+"/"+meta,hash=d["hash"],aux=aux,worker=j["worker"])
        if ctx.get("plate"):
            x["plate"]=ctx["plate"]
        self.app.remember(queue.record(self.store,j["id"],image=x))
        self.samples[j["worker"]]=round(.7*self.samples.get(j["worker"],seconds)+.3*seconds,2)
        return {"accepted":i}

    def handle(self,name,d):
        with self.app.LOCK:
            self.expire()
            if d["op"]=="poll":
                return self.poll(name,d)
            j=self.app.JOBS[d["id"]]
            require(j.get("worker")==name and j.get("_attempt")==d["attempt"])
            if d["op"]=="image":
                return self.upload(j,d)
            require(d["op"] in ("finish","fail"))
            if j["status"] in ("running","stopping"):
                if d["op"]=="finish":
                    require(j["status"]=="stopping" or len(j["images"])==len(list(cells(j))))
                self.app.remember(queue.record(self.store,j["id"],finish=True,
                    error="Worker failed. Inspect worker receipts." if d["op"]=="fail" else None))
            return {"status":self.app.JOBS[j["id"]]["status"]}
