"""CPU checks for H3 planning, dispatch, MP4 export and private snapshots. No worker or real studio."""
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image
import field_server as app
from h3_worker import H3Client, stage, result
from render_pool import H3, DIGEST, MOTION, Pool, digest, h3_plan, motion_submit
from storage import FieldStorage
from studios import Studio, current

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"deploy/h3"))
from render import graph_for, encode


def reject(fn,*args,**kwargs):
    try:
        fn(*args,**kwargs)
    except ValueError:
        return
    raise AssertionError("Invalid request accepted")


def run(root):
    import os
    app.STORE=FieldStorage(root,{})
    current.set(Studio("owner",False,"example.test","nonce","host"))
    app.RENDER=pool=Pool(app,dict(h3=digest(b"a"),old=digest(b"b")))
    key="field-123456abcdef"
    folder=app.STORE.create(key)
    (folder/"images").mkdir()
    rows=[]
    for i,color in enumerate(["red","green","blue"]):
        p=folder/f"images/{i}.png"
        Image.new("RGB",(512,600),color).save(p)
        rows.append(dict(k=key,file=f"../runs/fields/{key}/images/{p.name}",hash=digest(p.read_bytes()),params={}))
    app.remember(dict(**current.get().stamp(),id=key,status="complete",images=rows))
    refs=[dict(file=x["file"],hash=x["hash"]) for x in rows]
    old=dict(op="poll",protocol=1,state="standby",depth=0,digest=DIGEST,lab=False,
             ltx=MOTION,keyframes=1,editGiB=110)
    pool.handle("old",old)
    args=dict(renderer="h3",keyframes=refs,transitions=["Spread","Unfold","Gather"],loop=True,seed=21)
    def plan(**kw):
        return motion_submit(app,current.get(),{**args,**kw},True)
    reject(plan)
    assert pool.status()["h3State"]=="offline"
    client=H3Client(dict(origin="https://example.test",state=str(root/"worker")))
    client.request=lambda op,**kw:pool.handle("h3",dict(op=op,**kw))
    client.state="busy"
    assert not client.poll()
    assert pool.status()["h3"] and pool.status()["keyframes"]
    assert pool.status()["h3State"]=="busy"
    client.state="standby"
    assert not client.poll() and pool.status()["h3State"]=="ready"
    pool.workers["h3"]["seen"]-=36
    assert not pool.status()["h3"] and pool.status()["h3State"]=="offline"
    client.state="busy"
    assert not client.poll()
    assert [w["name"] for w in pool.status()["workers"]]==["old"]
    assert pool.status(True)["workers"][0]["model"]=="MiniMax H3"
    for count in range(2,6):
        for loop in (False,True):
            data=h3_plan(count,["Turn"]*(count-1+loop),loop)
            data.update(seed=0,fps=24,count=count)
            graph=graph_for(data)
            assert ("18" in graph)==loop
            assert len([n for n in graph.values() if n["class_type"]=="LoadImage"])==count
            assert graph["10"]["inputs"]["loop_all"]==loop
            assert ("loop_prompt" in graph["10"]["inputs"])==loop
    assert plan()["frames"]==153 and plan(loop=False,transitions=["1","2"])["frames"]==107
    for bad in (dict(loop=1),dict(transitions=["a","b"]),dict(transitions=["a"," ","c"]),
                dict(keyframes=refs[:1]),dict(renderer="unknown"),dict(target="old"),
                dict(keyframes=[dict(refs[0],hash="x"),*refs[1:]]),dict(graph={}),dict(prompt="LTX")):
        reject(plan,**bad)
    assert motion_submit(app,current.get(),dict(keyframes=refs,prompt="Fly"),True)["frames"]==57
    pending=motion_submit(app,current.get(),args,False)
    assert not pool.handle("old",old) and not client.poll()
    client.state="standby"
    packet=client.poll()
    j=packet["recipe"]
    assert j["renderer"]=="h3" and j["id"]==pending["id"]
    claim=dict(id=j["id"],attempt=packet["attempt"])
    assert client.poll(**claim)["status"]=="running"
    assert pool.status()["h3State"]=="busy"
    reject(stage,root/"bad",dict(j,inputs={**j["inputs"],"guide0.png":"AAAA"}))
    path=root/"take"
    stage(path,j)
    graph=graph_for(j["motion"])
    assert graph["10"]["inputs"]["loop_prompt"]=="Gather"
    assert graph["12"]["inputs"]["noise_seed"]==21
    frames=path/"output/frames"
    frames.mkdir(parents=True)
    for i in range(153):
        shutil.copyfile(path/f"input/guide{i//51}.png",frames/f"frame_{i:05}_.png")
    (path/"timing.json").write_text("{}")
    before=Path.cwd()
    try:
        os.chdir(path)
        encode(j["motion"])
    finally:
        os.chdir(before)
    upload=result(path,claim)
    reject(client.deliver,dict(upload,h3="AAAA"))
    reject(client.deliver,dict(upload,receipt=dict(upload["receipt"],frames=100)))
    client.deliver(upload)
    client.deliver(upload)
    assert client.request("finish",**claim)["status"]=="complete"
    movie=app.JOBS[j["id"]]["images"][0]
    assert movie["model"]=="MiniMax H3" and movie["clip"].endswith("/h3.mp4")
    assert app.STORE.visible(app.STORE.media(movie["clip"]))
    src=dict(file=movie["file"],hash=movie["hash"])
    for offset,copies in [(0,1),(0,3),(30,2),(152,1)]:
        dest=root/"export.mp4"
        dest.write_bytes(app.export_motion(dict(**src,start=offset,copies=copies)))
        stream=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_streams",
                                                  "-of","json",dest]))["streams"][0]
        assert int(stream["nb_read_frames"])==153*copies and stream["avg_frame_rate"]=="24/1"
        pixel=subprocess.check_output(["ffmpeg","-v","error","-i",dest,"-frames:v","1","-vf","scale=1:1",
                                       "-pix_fmt","rgb24","-f","rawvideo","-"])
        assert pixel.index(max(pixel))==((132+offset)%153)//51
    for offset,copies in [(-1,1),(153,1),(True,1),(1,4)]:
        reject(app.export_motion,dict(**src,start=offset,copies=copies))
    copy=app.publish(dict(**src,clip=True))
    shared=app.JOBS[copy["id"]]
    assert shared["motion"]["loop"] and "Gather" not in json.dumps(shared)
    assert shared["images"][0]["clip"].endswith("/h3.mp4")
    priv=current.set(Studio("other",False,"example.test","nonce","host"))
    reject(app.export_motion,dict(**src,start=0,copies=1))
    current.reset(priv)
    # Run the actual dedicated client, substituting only the guarded Linux commands.
    pending=motion_submit(app,current.get(),args,False)
    def simulate(cmd,cwd):
        assert cmd[0]=="systemd-run" and cmd[-1]=="once"
        assert {"--property=MemoryHigh=104G","--property=MemoryMax=110G","--property=MemorySwapMax=0"} <= set(cmd)
        spec=json.loads((cwd/"motion.json").read_text())
        assert spec["transitions"]==args["transitions"]
        receipt=json.loads((path/"result.json").read_text())
        receipt["job"]=spec
        (cwd/"result.json").write_text(json.dumps(receipt))
        for file in ("poster.png","h3.mp4"):
            shutil.copyfile(path/file,cwd/file)
        return process
    with patch("h3_worker.subprocess.run") as guard, patch("h3_worker.subprocess.Popen") as launch:
        from unittest.mock import MagicMock
        process=MagicMock()
        process.__enter__.return_value=process
        process.poll.return_value=process.wait.return_value=0
        launch.side_effect=simulate
        guard.return_value.returncode=75
        client.cycle()
        launch.assert_not_called()
        assert app.JOBS[pending["id"]]["status"]=="queued"
        guard.return_value.returncode=0
        client.cycle()
        assert app.JOBS[pending["id"]]["status"]=="complete"
    stopped=motion_submit(app,current.get(),dict(args,loop=False,transitions=["A","B"]),False)
    packet=client.poll()
    assert packet["recipe"]["id"]==stopped["id"]
    app.stop(app.JOBS[stopped["id"]])
    claim=dict(id=stopped["id"],attempt=packet["attempt"])
    assert client.poll(**claim)["status"]=="stopping"
    assert client.request("finish",**claim)["status"]=="stopped"
    print("H3 planning, isolated routing, graph, encoding, frame rotation, repeats, sharing and cancellation passed")


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        run(Path(tmp))
