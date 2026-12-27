"""Exercise real Curiosities against temporary directories, never the personal mounts."""
import base64
import io
import tempfile
from pathlib import Path
from PIL import Image
import bridge

with tempfile.TemporaryDirectory() as tmp:
    bridge.ROOT=Path(tmp)/"one"
    first=bridge.dispatch({"action":"info"})["library"]
    buf=io.BytesIO()
    Image.new("RGB",(120,120),"teal").save(buf,"PNG")
    raw=buf.getvalue()
    save=dict(action="collect",library=first,collection="Patterns",title="Teal",
              image=base64.b64encode(raw).decode(),sha256=bridge.digest(raw),note="A starting point")
    receipt=bridge.dispatch(save)
    assert receipt["status"]=="complete" and receipt==bridge.dispatch(save)
    browse=dict(action="browse",library=first,query="",collection="Patterns",offset=0)
    row,=bridge.dispatch(browse)["items"]
    assert row["reference"]==receipt["reference"]
    assert bridge.dispatch(dict(row,library=first,action="thumbnail"))["jpeg"]
    source=bridge.dispatch(dict(row,library=first,action="import"))
    assert base64.b64decode(source["image"])==raw and source["observation"]==save["note"]
    bridge.ROOT=Path(tmp)/"two"
    second=bridge.dispatch({"action":"info"})["library"]
    assert second!=first and not bridge.dispatch(dict(browse,library=second))["items"]
    try:
        bridge.dispatch(dict(row,library=first,action="import"))
    except ValueError:
        pass
    else:
        raise AssertionError("Cross-library request")
print("Clean libraries, verified original, observation, retry, thumbnail and isolation passed")
