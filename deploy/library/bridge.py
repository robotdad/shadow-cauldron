"""One networkless process per home. Only its own library and private socket are mounted."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import socketserver

from PIL import Image, ImageOps
from curiosities import lib

ROOT = Path("/library")
PROJECT = "Shadow Cauldron"
MAX_IMAGE = 12 * 1024 * 1024
LIMIT = 18 * 1024 * 1024


def manage(action, **kwargs):
    return lib.manage(lib.ManageRequest(action=action, **kwargs), ROOT)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def original(ref):
    return next((a for a in reversed(ref["assets"]) if a["role"]=="original"
                 and a["media_type"].startswith("image/") and a["bytes"]<=MAX_IMAGE), None)


def retained(reference, asset_id):
    data = manage("get", reference_id=reference, project=PROJECT)
    ref = data["reference"]
    asset = original(ref)
    if not ref["retained"] or not asset or asset["id"]!=asset_id:
        raise ValueError("Refresh this selection.")
    path = Path(data["assets"][asset_id])
    if path.resolve().parent!=ROOT.resolve()/"objects" or path.stat().st_size>MAX_IMAGE:
        raise ValueError("Unexpected original.")
    raw = path.read_bytes()
    if digest(raw)!=asset["sha256"]:
        raise ValueError("Original changed.")
    return data, raw


def dispatch(d):
    action = d["action"]
    info = manage("info")
    identity = info["library"]["id"]
    if action=="info":
        return dict(library=identity, retained=info["retained"])
    if d["library"]!=identity:
        raise ValueError("Library changed.")
    if action=="browse":
        results=manage("retrieve",query=d["query"],collection=d["collection"] or None)
        rows=[]
        for ref in reversed(results["references"]):
            asset=original(ref)
            if not asset or not ref["retained"]:
                continue
            rows.append(dict(reference=ref["id"],asset=asset["id"],sha256=asset["sha256"],
                title=ref["source"]["title"][:120] or asset["filename"][:120],
                collections=ref["collections"][:8]))
        start=d["offset"]
        return dict(items=rows[start:start+12],total=len(rows))
    if action in ("thumbnail","import"):
        data,raw=retained(d["reference"],d["asset"])
        if digest(raw)!=d["sha256"]:
            raise ValueError("Selection changed.")
        with Image.open(io.BytesIO(raw)) as im:
            if max(im.size)>4096 or getattr(im,"is_animated",False):
                raise ValueError("Choose a still up to 4096 pixels per side.")
            if action=="thumbnail":
                im.thumbnail((256,256))
                thumb=ImageOps.exif_transpose(im).convert("RGB")
                thumb.info.clear()
                buf=io.BytesIO()
                thumb.save(buf,format="JPEG",quality=82)
                return dict(jpeg=base64.b64encode(buf.getvalue()).decode())
        annotations=data["annotations"]
        return dict(image=base64.b64encode(raw).decode(),
                    title=data["reference"]["source"]["title"][:100] or "Curiosities study",
                    observation=annotations[-1]["text"][:4000] if annotations else "")
    if action!="collect":
        raise ValueError("Unknown request.")
    raw=base64.b64decode(d["image"],validate=True)
    if len(raw)>MAX_IMAGE or digest(raw)!=d["sha256"]:
        raise ValueError("Invalid original.")
    # Stable location lets Curiosities recognize retries. Nothing is fetched from a URL.
    path=Path("/tmp")/(digest(raw)+".png")
    payload=dict(source=dict(location=str(path),title=d["title"],context={"sha256":digest(raw)}),
                 project=PROJECT,collection=d["collection"],note=d["note"])
    try:
        path.write_bytes(raw)
        key=digest(json.dumps(payload,sort_keys=True).encode())
        receipt=lib.collect(lib.SaveRequest(**payload,request_id=key,retry_partial=True),ROOT)
    finally:
        path.unlink(missing_ok=True)
    ref=receipt.reference_id
    if receipt.status!="complete":
        return dict(status="partial",reference=ref)
    record=manage("get",reference_id=ref,project=PROJECT)["reference"]
    data,saved=retained(ref,original(record)["id"])
    if (raw!=saved or d["collection"] not in record["collections"]
            or not any(x["text"]==d["note"] for x in data["annotations"])):
        raise ValueError("Unverified receipt.")
    return dict(status="complete",reference=ref,collection=d["collection"],sha256=digest(raw))


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(35)
        try:
            body=json.loads(self.rfile.readline(LIMIT))
            result=dispatch(body)
        except Exception as exc:
            print("Library operation failed",type(exc).__name__,flush=True)
            result={"error":"Check the library connection and the selected original. Use a still up to 4096 pixels and 12 MiB."}
        self.wfile.write(json.dumps(result).encode()+b"\n")


if __name__=="__main__":
    os.umask(0o077)
    sock=Path("/bridge/library.sock")
    if sock.is_socket():
        sock.unlink()
    with socketserver.UnixStreamServer(str(sock),Handler) as server:
        sock.chmod(0o660)
        server.serve_forever()
