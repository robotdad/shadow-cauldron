# /// script
# requires-python = ">=3.13"
# dependencies = ["image-design @ git+https://github.com/DavidKoleczek/image-design-smart-tool@4924443d92e29de7a9a94e00d7adb6eee14590c7"]
# ///
"""Exchange PNG versions with a local Image Design workspace, without an agent or API key."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import tempfile

from image_design import lib
from PIL import Image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["send", "revise", "return", "compare"])
    parser.add_argument("name", help="Workspace image name, e.g. studies/surf.png")
    parser.add_argument("path", type=Path, help="Input PNG for send/revise, output folder for return")
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--version", help="Return an earlier version such as v2")
    args = parser.parse_args()
    root = args.workspace.resolve()
    root.mkdir(parents=True, exist_ok=True)
    name = args.name
    if not name.lower().endswith(".png") or any(not re.fullmatch(r"[\w -][\w .-]*",p) for p in name.split("/")):
        parser.error("Choose a relative PNG name.")
    links = root / ".shadow-cauldron"
    links.mkdir(exist_ok=True)
    def record(item):
        return links / (hashlib.sha256(item.id.encode()).hexdigest()+".json")

    with tempfile.TemporaryDirectory() as temp:
        if args.action in ("return", "compare"):
            item = lib.view_image(name, workspace=root)
            if not item.id or not record(item).is_file():
                parser.error("Choose a linked still image.")
            link = json.loads(record(item).read_text(encoding="utf8"))
            versions = [args.version]
            if args.action == "compare":
                if args.version:
                    parser.error("Use return for a single version.")
                versions = [v.id for v in item.versions if v.sha256 != link["initial"]]
                if not versions:
                    parser.error("This image has no saved revisions yet.")
            args.path.mkdir(parents=True, exist_ok=True)
            for requested in versions:
                with tempfile.TemporaryDirectory(dir=temp) as frames:
                    view = lib.view_image(name, version=requested, frames_output=Path(frames), workspace=root)
                    if view.id != item.id or len(view.viewed.frames)!=1:
                        parser.error("Choose a linked still image.")
                    version = requested or view.current or "working"
                    if not re.fullmatch(r"v[0-9]+|working",version):
                        parser.error("Unknown version.")
                    data = (Path(frames)/"frame-0.png").read_bytes()
                out = args.path / f"sc-{link['parent']}-{version}-{hashlib.sha256(data).hexdigest()[:12]}.png"
                if not out.exists() or out.read_bytes()!=data:
                    with out.open("xb") as f:
                        f.write(data)
                print(out)
            return
        parent = re.fullmatch(r"sc-([0-9a-f]{64})(?: \(\d+\))?\.png",args.path.name)
        if args.action=="send" and not parent:
            parser.error("Use the original filename from Image Design → Download PNG.")
        clean = Path(temp)/"image.png"
        with Image.open(args.path,formats=["PNG"]) as image:
            if image.is_animated or max(image.size)>4096:
                parser.error("Choose a still PNG up to 4096 pixels per side.")
            pixels = image.convert("RGBA" if "A" in image.getbands() else "RGB")
            pixels.info.clear()
            pixels.save(clean)
        if args.action=="send":
            item = lib.import_image(path=clean, name=name, workspace=root)
            with record(item).open("x",encoding="utf8") as f:
                json.dump(dict(parent=parent[1],initial=item.sha256),f)
        else:
            current = lib.view_image(name, workspace=root)
            if not current.id or not record(current).is_file():
                parser.error("Send a source first.")
            item = lib.add_image_version(name=name, path=clean, workspace=root)
        print(item.name, item.current, item.sha256)


if __name__=="__main__":
    main()
