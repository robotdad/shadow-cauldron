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


def check_route(root):
    cfg=dict(origin="https://studio.test:8193",state=str(root/"direct"),
             name="test",key="synthetic",certificate=digest(b"test certificate"))
    with patch.dict(worker.os.environ,SHADOW_COORDINATOR_IP="192.0.2.10"), \
         patch.object(worker.socket,"create_connection") as connect, \
         patch.object(worker.ssl,"SSLContext") as context, \
         patch.object(worker.http.client,"HTTPSConnection") as https:
        client=worker.Client(cfg)
        conn=https.return_value
        tls=context.return_value.wrap_socket
        tls.return_value.getpeercert.return_value=b"wrong certificate"
        try:
            client.request("poll")
        except ValueError:
            pass
        else:
            raise AssertionError("Mismatched coordinator certificate accepted")
        conn.request.assert_not_called()
        conn.port=8193
        tls.return_value.getpeercert.return_value=b"test certificate"
        response=conn.getresponse.return_value
        response.status=200
        response.read.return_value=b"{}"
        assert client.request("poll")=={}
        assert connect.call_args.args[0]==("192.0.2.10",8193)
        assert tls.call_args.kwargs["server_hostname"]=="studio.test"
        assert https.call_args.args[:2]==("studio.test",8193)
        conn.request.assert_called_once()
    sys_cfg=dict(origin="https://studio.test",state=str(root/"system"),
                 name="test",key="synthetic",certificate="system")
    with patch.object(worker.ssl,"create_default_context") as default_ctx, \
         patch.object(worker.http.client,"HTTPSConnection") as https:
        ctx=default_ctx.return_value
        conn=https.return_value
        conn.getresponse.return_value.status=200
        conn.getresponse.return_value.read.return_value=b"{}"
        assert worker.Client(sys_cfg).request("poll")=={}
        assert ctx.minimum_version==worker.ssl.TLSVersion.TLSv1_2
        conn.connect.assert_called_once()
        conn.request.assert_called_once()
    bad_cfg=dict(origin="https://studio.test",state=str(root/"bad"),
                 name="test",key="synthetic",certificate="not-a-sha256")
    with patch.object(worker.ssl,"SSLContext"), \
         patch.object(worker.http.client,"HTTPSConnection") as https:
        https.return_value.sock.getpeercert.return_value=b"test certificate"
        try:
            worker.Client(bad_cfg).request("poll")
        except ValueError:
            pass
        else:
            raise AssertionError("Malformed certificate pin accepted")
        https.return_value.request.assert_not_called()


def run(root):
    check_route(root)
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
    origin=dict(file=x["file"],hash=x["hash"])
    clean=app.design_request(dict(origin,action="export"))
    png=worker.base64.b64decode(clean["png"])
    assert "experiment" not in Image.open(io.BytesIO(png)).info
    def part(data,offset,**kw):
        return app.design_request(dict(origin,action="return",offset=offset,
            chunk=worker.base64.b64encode(data).decode(),note="Local revision",**kw))
    packet=part(png[:100],0)
    rev=part(png[100:],100,last=True,upload=packet["upload"])
    assert app.JOBS[rev["id"]]["parentHash"]==x["hash"]
    assert app.resolve(rev["url"])["image"]["hash"]==digest(png)
    for mode in ["evolve","replay"]:
        k=app.start(dict(mode=mode,axis="steps",values=[4],file=x["file"],hash=x["hash"]))
        client.execute(client.poll())
        assert app.JOBS[k]["status"]=="complete"
        x=app.JOBS[k]["images"][0]
    import render_pool as edits
    plan=edits.submit(app.STORE,current.get(),lambda ref:x,
                      dict(instructions=["Turn to bronze","Add rain"],sequence=True),False,app.remember)
    k=plan["id"]
    assert not client.poll() and not pool.handle("b",other)
    packet=pool.handle("b",dict(other,state="standby",ideogram=edits.EDIT_REVISION,editGiB=100))
    assert app.transform_available()
    recipe=packet["recipe"]
    claim=dict(id=k,attempt=packet["attempt"])
    source=recipe["inputs"]["source"]
    assert recipe["edits"]["edit1"]["references"]==["edit0.png"]
    for i,cell in enumerate(recipe["edits"].values()):
        receipt=dict(job=cell,seed=cell["seed"],sha256=source["hash"],sources=["wrong"],
                     model="ideogram-ai/Ideogram-4.6-dev",revision=edits.EDIT_REVISION,
                     preset="V4_6_TURBO_12",snapback=True)
        payload=dict(op="image",**claim,index=i,receipt=receipt,**source)
        try:
            pool.handle("b",payload)
        except ValueError:
            pass
        else:
            raise AssertionError("Wrong ancestry accepted")
        receipt["sources"]=[source["hash"]]
        assert pool.handle("b",payload)==pool.handle("b",payload)=={"accepted":i}
    assert pool.handle("b",dict(op="finish",**claim))["status"]=="complete"
    first,last=app.JOBS[k]["images"]
    assert last["editStep"]["source"]==first["file"] and current.get().owns(app.JOBS[k])
    pool.handle("b",other)
    k=app.start(dict(mode="compose",file=x["file"],hash=x["hash"],mask=dict(plate=dict(family="mandala")),
                     axis="rotation",values=[0,5],target="a"))
    client.execute(client.poll())
    assert app.JOBS[k]["status"]=="complete"
    capable=dict(other,ltx=edits.MOTION,state="standby",editGiB=110)
    assert not pool.handle("b",capable)
    params=dict(run=k,reference=dict(file=x["file"],hash=x["hash"]),prompt="Light moves",seed=3)
    plan=edits.motion_submit(app,current.get(),params,True)
    assert plan["frames"]==9
    result=edits.motion_submit(app,current.get(),params,False)
    assert not client.poll()
    packet=pool.handle("b",capable)
    recipe=packet["recipe"]
    assert len(recipe["inputs"])==4
    claim=dict(id=result["id"],attempt=packet["attempt"])
    poster=recipe["inputs"]["guide0.png"]
    clip=b"0000ftypstub"
    encoded=edits.base64.b64encode(clip).decode()
    receipt=dict(job=recipe["motion"],hashes=dict(compare=digest(clip),ltx=digest(clip)))
    assert pool.handle("b",dict(op="image",**claim,index=0,png=poster,compare=encoded,ltx=encoded,
                               hash=digest(edits.base64.b64decode(poster)),receipt=receipt))=={"accepted":0}
    assert pool.handle("b",dict(op="finish",**claim))["status"]=="complete"
    still=app.JOBS[result["id"]]["images"][0]
    copy=app.publish(dict(file=still["file"],hash=still["hash"],comparison=True))
    shared=app.JOBS[copy["id"]]
    assert "comparison" in shared["images"][0] and "clip" not in shared["images"][0]
    assert "Light moves" not in json.dumps(shared) and not app.visible(copy["id"])
    assert app.STORE.visible(app.STORE.media(shared["images"][0]["comparison"]))
    capable.update(keyframes=1)
    pool.handle("b",capable)
    params=dict(keyframes=[dict(file=x["file"],hash=x["hash"])]*2,prompt="Fly",seed=4)
    plan=edits.motion_submit(app,current.get(),params,True)
    assert plan["positions"]==[0,56] and plan["frames"]==57
    result=edits.motion_submit(app,current.get(),params,False)
    packet=pool.handle("b",capable)
    assert set(packet["recipe"]["inputs"])=={"guide0.png","guide1.png"}
    claim=dict(id=result["id"],attempt=packet["attempt"])
    receipt=dict(job=packet["recipe"]["motion"],hashes=dict(ltx=digest(clip)))
    pool.handle("b",dict(op="image",**claim,index=0,png=poster,ltx=encoded,
                         hash=digest(edits.base64.b64decode(poster)),receipt=receipt))
    assert pool.handle("b",dict(op="finish",**claim))["status"]=="complete"
    movie=app.JOBS[result["id"]]["images"][0]
    assert movie["clip"] and "comparison" not in movie
    copy=app.publish(dict(file=movie["file"],hash=movie["hash"],clip=True))
    shared=app.JOBS[copy["id"]]
    assert shared["images"][0]["clip"] and "Fly" not in json.dumps(shared)
    token=current.set(Studio("test",True,"studio.test","nonce","host",False))
    try:
        public=shared["images"][0]
        ref=dict(file=public["file"],hash=public["hash"])
        original=app.design_request(dict(action="export",**ref))
        branch=app.design_request(dict(action="return",**ref,note="My private design",chunk=original["png"],offset=0,last=True))
        assert not app.visible(branch["id"]) and "/shared/" not in branch["url"]
        draft=edits.motion_submit(app,current.get(),dict(keyframes=[ref],prompt="Wind"),False)
        assert not app.visible(draft["id"]) and "/shared/" not in draft["url"]
        mask=Image.new("RGBA",(512,512))
        mask.paste("white",(90,90,200,200))
        buf=io.BytesIO()
        mask.save(buf,format="PNG")
        intent=dict(mode="design",prompt="Make the glass blue",feather=4,
                    selection=edits.base64.b64encode(buf.getvalue()).decode(),**ref)
        study=edits.submit(app.STORE,current.get(),lambda r:public,intent,False,app.remember)
        assert not app.visible(study["id"])
    finally:
        current.reset(token)
    assert app.visible(branch["id"]) and app.visible(draft["id"])
    app.stop(app.JOBS[draft["id"]])
    assert app.visible(study["id"]) and not pool.handle("b",capable)
    packet=pool.handle("b",dict(capable,design=1,ideogram=edits.EDIT_REVISION))
    recipe=packet["recipe"]
    assert recipe["selection"] and recipe["design"]["feather"]==4
    claim=dict(id=study["id"],attempt=packet["attempt"])
    cell=recipe["edits"]["edit0"]
    def version(position):
        img=Image.open(io.BytesIO(edits.base64.b64decode(original["png"]))).convert("RGB")
        img.putpixel(position,(21,123,198))
        buf=io.BytesIO()
        img.save(buf,format="PNG")
        data=buf.getvalue()
        receipt=dict(job=cell,seed=cell["seed"],sha256=digest(data),sources=[public["hash"]],
                     model="ideogram-ai/Ideogram-4.6-dev",revision=edits.EDIT_REVISION,
                     design=dict(tool="Image Design",original="v1",version="v2",sha256=digest(data)),
                     preset="V4_6_TURBO_12",snapback=True)
        return dict(op="image",**claim,index=0,png=edits.base64.b64encode(data).decode(),
                    hash=digest(data),receipt=receipt)
    try:
        pool.handle("b",version((0,0)))
    except ValueError:
        pass
    else:
        raise AssertionError("Design changed a protected pixel")
    assert pool.handle("b",version((110,110)))=={"accepted":0}
    assert pool.handle("b",dict(op="finish",**claim))["status"]=="complete"
    pool.handle("b",other)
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
    print("Worker identity, routing, exclusivity, upload retry, Evolve, Replay, Transform, motion, private sharing, cancellation and loss passed")


if __name__=="__main__":
    with TemporaryDirectory() as tmp, patch.object(worker.fw.lab,"submit",submit), \
            patch.object(worker,"api",return_value=dict(queue_pending=[],queue_running=[])), \
            patch.object(worker.fw.comp,"input_dir",return_value=Path(tmp)/"input"):
        worker.fw.lab.RUNTIME_INFO={"checkpoint_sha256":DIGEST}
        run(Path(tmp))
