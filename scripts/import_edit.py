"""Register a reference edit from a local PNG, a parent receipt and a creative note."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from datetime import datetime, timezone

from PIL import Image
from sweep import ROOT, save_json, sha256

OUT = ROOT / "runs/fields"


def register(receipt_path, story_path):
    receipt = json.loads(receipt_path.read_text(encoding="utf-8-sig"))
    story = json.loads(story_path.read_text(encoding="utf-8-sig"))
    source = receipt_path.parent / receipt["image"]
    parent = receipt["source"]
    parent_hash = receipt["source_sha256"].lower()
    parent_path = (ROOT / "field-guide" / parent).resolve()
    if not parent_path.is_relative_to(ROOT/"runs") or sha256(parent_path) != parent_hash:
        raise ValueError("Parent not in runs or hash mismatch")
    catalog = json.loads((ROOT/"field-guide/catalog.js").read_text(encoding="utf-8").removeprefix("const studies="))
    items = [dict(x,k=k) for k,rows in catalog.items() if isinstance(rows,list) for x in rows]
    for path in OUT.glob("*/field.json"):
        items.extend(json.loads(path.read_text(encoding="utf-8"))["images"])
    x = next(x for x in items if x["file"]==parent and x["hash"]==parent_hash)
    digest = sha256(source)
    if digest != receipt["sha256"].lower():
        raise ValueError("Edit hash mismatch")
    for k in ("title","provider","request","decision","editPrompt","branchPrompt"):
        if not isinstance(story[k],str) or not story[k].strip():
            raise ValueError(f"Missing {k}")
    with Image.open(source) as im:
        im.load()
        if im.format!="PNG" or im.width!=im.height or im.mode!="RGB":
            raise ValueError("Expected a square RGB PNG")
        side=im.width
    key="field-"+hashlib.sha256((parent+parent_hash+digest).encode()).hexdigest()[:12]
    folder=OUT/key
    if (folder/"field.json").exists():
        existing=json.loads((folder/"field.json").read_text(encoding="utf-8"))
        if existing["story"]!=story or sha256(folder/"images/000.png")!=digest:
            raise ValueError("Existing entry differs. Preserve it and check the record.")
        return key
    folder.mkdir()
    for d in ("images","metadata"):
        (folder/d).mkdir()
    target=folder/"images/000.png"
    shutil.copyfile(source,target)
    if sha256(target)!=digest:
        raise ValueError("Copy did not verify")
    with Image.open(target) as im:
        im.thumbnail((320,320))
        im.save(folder/"images/000.jpg",quality=93)
    defaults=x.get("branchDefaults",x["params"])
    defaults={k:defaults[k] for k in ("seed","steps","sampler_name","scheduler","cfg")}
    path=f"../runs/fields/{key}"
    entry=dict(k=key,file=path+"/images/000.png",meta=path+"/metadata/000.json",
               thumb=path+"/images/000.jpg",hash=digest,model=story["provider"],
               prompt=story["branchPrompt"],params={"width":side,"height":side},
               imported=True,branchDefaults=defaults)
    job=dict(id=key,parent=parent,parentRun=x["k"],parentHash=parent_hash,mode="import",
             axis="edit",values=[story["title"]],rowAxis=None,rowValues=[],story=story,
             created=datetime.now(timezone.utc).isoformat(),status="complete",images=[entry])
    save_json(folder/"metadata/000.json",dict(receipt=receipt,story=story,asset=entry,
              original=source.relative_to(ROOT).as_posix(),localWorkingSize=768))
    save_json(folder/"pending.json",job)
    (folder/"pending.json").rename(folder/"field.json")
    return key


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt",type=Path)
    parser.add_argument("story",type=Path)
    args=parser.parse_args()
    print(register(args.receipt.resolve(),args.story.resolve()))

