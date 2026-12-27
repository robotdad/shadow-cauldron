"""Publish a selection as independent pixel copies. Only the manifest commits a field."""
from datetime import datetime, timezone
import json
import uuid
import shutil

from PIL import Image
from sweep import save_json, sha256
from studios import current


def starters(store):
    from init_studio import plates
    folder=store.folder("seedplates")
    index=folder/"catalog.json"
    if not index.exists():
        if folder.exists():
            raise ValueError("Check incomplete seedplates folder")
        rows=plates(folder)
        save_json(index,rows)
    return json.loads(index.read_text(encoding="utf8"))


def snapshot(store, sources, prompt, *, frames=None, media="comparison"):
    if not sources or not isinstance(prompt,str) or len(prompt)>4000:
        raise ValueError("Choose images and an optional shared prompt.")
    key="field-"+uuid.uuid4().hex[:12]
    folder=store.create(key)
    for sub in ("images","metadata"):
        (folder/sub).mkdir()
    job=dict(id=key,mode="snapshot",studio="host:shared" if current.get().provider=="host" else "shared",author=current.get().user,
        parent=None,parentRun=None,parentHash=None,status="complete",images=[],
        created=datetime.now(timezone.utc).isoformat(),axis="position",
        values=list(range(1,len(sources)+1)),rowAxis=None,rowValues=[],prompt=prompt.strip())
    for i,x in enumerate(sources):
        src=store.media(x["file"])
        if sha256(src)!=x["hash"]:
            raise ValueError("Source changed. Nothing published.")
        name=f"{i:03d}"
        base=f"../runs/fields/{key}"
        dest=folder/f"images/{name}.png"
        with Image.open(src) as original:
            image=original.convert("RGBA" if "A" in original.getbands() else "RGB")
            image.info.clear()
            image.save(dest)
        w,h=image.size
        image.thumbnail((320,320))
        image.convert("RGB").save(dest.with_suffix(".jpg"),quality=90)
        row=dict(k=key,file=f"{base}/images/{name}.png",thumb=f"{base}/images/{name}.jpg",
            meta=f"{base}/metadata/{name}.json",hash=sha256(dest),model="Shared image",
            imported=True,snapshot=True,prompt=job["prompt"],params=dict(width=w,height=h,position=i+1),
            branchDefaults=dict(seed=0,steps=24,cfg=5,scheduler="normal",sampler_name="euler"))
        if frames is not None:
            filename="compare.mp4" if media=="comparison" else ("h3.mp4" if x[media].endswith("/h3.mp4") else "ltx.mp4")
            shutil.copyfile(store.media(x[media]),folder/"images"/filename)
            job.update(motion=dict(frames=frames,fps=24),displayName="Motion" if media=="clip" else "Motion comparison")
            row[media]=base+"/images/"+filename
        save_json(folder/f"metadata/{name}.json",dict(author=job["author"],asset=row))
        job["images"].append(row)
    # Never include the private identifiers in the served manifest or in any derivative.
    save_json(folder/"origin.json",[dict(file=x["file"],hash=x["hash"]) for x in sources])
    return job
