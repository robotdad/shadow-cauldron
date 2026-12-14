"""Exercise two outbound workers against an isolated library with a synthetic Comfy receipt."""
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PIL import Image, PngImagePlugin
import field_server as app
from render_pool import Pool, DIGEST, digest
import remote_worker as worker
from storage import FieldStorage
from studios import Studio, current


def submit(path,index,workflow,context):
    png=PngImagePlugin.PngInfo()
    png.add_text("experiment",json.dumps(dict(context=context,generation_graph=workflow,
                                               runtime=worker.fw.lab.RUNTIME_INFO)))
    target=path/f"images/{index:03d}.png"
    Image.new("RGB",(768,768),"green").save(target,pnginfo=png)
    (path/f"graphs/{index:03d}-submitted.json").write_text('{"prompt_id":"synthetic"}')
    return target


def run(root):
    app.STORE=FieldStorage(root/"studio",{})
    current.set(Studio("test",False,"studio.test","nonce","host",False))
    pool=app.RENDER=Pool(app,{"a":digest(b"one"),"b":digest(b"two")})
    pool.admins=set()
    assert not pool.authorize("a","two") and pool.authorize("b","two")
    client=worker.Client({"origin":"https://studio.test","state":str(root/"a")})
    client.state="ready"
    client.lab=True
    uploads=[]
    def post(op,**data):
        if op=="image":
            uploads.append(dict(op=op,**data))
        return pool.handle("a",dict(op=op,**data))
    client.request=post
    other=dict(op="poll",protocol=1,state="ready",depth=0,digest=DIGEST,lab=False)
    spec=dict(mode="prompt",prompt="A green door",axis="seed",values=[2,3])
    k=app.start(dict(spec,target="a"))
    assert not pool.handle("b",other)
    packet=client.poll()
    assert not client.poll() and not pool.handle("b",other)
    client.execute(packet)
    j=app.JOBS[k]
    assert j["status"]=="complete" and len(j["images"])==2
    assert pool.handle("a",uploads[0])=={"accepted":0}
    try:
        pool.handle("b",uploads[0])
    except ValueError:
        pass
    else:
        raise AssertionError("Wrong worker accepted")
    x=j["images"][0]
    for mode in ["evolve","replay"]:
        k=app.start(dict(mode=mode,axis="steps",values=[4],file=x["file"],hash=x["hash"]))
        client.execute(client.poll())
        assert app.JOBS[k]["status"]=="complete"
        x=app.JOBS[k]["images"][0]
    k=app.start(spec)
    packet=client.poll()
    assert packet
    app.stop(app.JOBS[k])
    client.execute(packet)
    assert app.JOBS[k]["status"]=="stopped"
    k=app.start(spec)
    assert client.poll()
    app.JOBS[k]["_until"]=0
    assert not pool.handle("b",other)
    assert app.JOBS[k]["status"]=="interrupted"
    print("Worker identity, routing, exclusivity, upload retry, Evolve, Replay, cancellation and loss passed")


if __name__=="__main__":
    with TemporaryDirectory() as tmp, patch.object(worker.fw.lab,"submit",submit), \
            patch.object(worker,"api",return_value=dict(queue_pending=[],queue_running=[])), \
            patch.object(worker.fw.comp,"input_dir",return_value=Path(tmp)/"input"):
        worker.fw.lab.RUNTIME_INFO={"checkpoint_sha256":DIGEST}
        run(Path(tmp))
