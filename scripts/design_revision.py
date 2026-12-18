"""Build a per-attempt Image Design workspace using local pixels only."""
from pathlib import Path
import hashlib
import json
import sys


def offline(event, _args):
    if event in ("socket.connect", "socket.getaddrinfo", "subprocess.Popen", "os.system"):
        raise PermissionError("Only local revision operations are enabled.")


if __name__ == "__main__":
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (2**30, 2**30))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    sys.addaudithook(offline)

from image_design import lib
from PIL import Image


def revision(folder):
    workspace = folder / "design"
    workspace.mkdir(mode=0o700)
    with Image.open(folder / "source.png") as source, Image.open(folder / "edit0.png") as proposal:
        if source.size != proposal.size or max(source.size) > 1536:
            raise ValueError("Expected a matching still.")
        mode = "RGBA" if "A" in source.getbands() else "RGB"
        before = source.convert(mode)
        after = proposal.convert(mode)
        if mode == "RGBA":
            after.putalpha(before.getchannel("A"))
        mask = folder / "selection.png"
        if mask.exists():
            with Image.open(mask) as selected:
                if selected.size != before.size or selected.mode != "L":
                    raise ValueError("Invalid selection.")
                after = Image.composite(after, before, selected)
    for label, image in (("original", before), ("revision", after)):
        image.info.clear()
        image.save(workspace / (label + ".png"))
    name = "study.png"
    first = lib.import_image(path=workspace / "original.png", name=name, workspace=workspace)
    next_version = lib.add_image_version(name=name, path=workspace / "revision.png", workspace=workspace)
    # Read back the selected version through Image Design rather than serving its private workspace.
    output = workspace / "preview"
    output.mkdir()
    view = lib.view_image(name, version=next_version.current, frames_output=output, workspace=workspace)
    if first.id != view.id or len(view.viewed.frames) != 1:
        raise ValueError("Unexpected Image Design revision.")
    data = (output / "frame-0.png").read_bytes()
    (folder / "result.png").write_bytes(data)
    (folder / "version.json").write_text(json.dumps(dict(
        tool="Image Design", original=first.current, version=next_version.current,
        sha256=hashlib.sha256(data).hexdigest())), encoding="utf8")


if __name__ == "__main__":
    revision(Path.cwd())
