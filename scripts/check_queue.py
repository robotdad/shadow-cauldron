"""Exercise the real field scheduler with temporary storage and a fake worker."""
import json
import threading
import time
import tempfile
from pathlib import Path
from PIL import Image
import field_server as app
import field_worker as worker
import field_queue as queue
from storage import FieldStorage


def verify():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        app.HOME=root/"field-guide"
        app.STORE=FieldStorage(root,{})
        worker.STORE=FieldStorage(root,{})
        worker.RUNTIME=worker.FORGE=root
        (queue.spool(app.STORE)/"configured").touch()
        app.HOME.mkdir()
        (app.HOME/"catalog.js").write_text("const studies={}")
        (root/"main.py").touch()
        (root/worker.lab.MODEL).touch()
        app.load()
        request=dict(mode="prompt",prompt="A red prism",negative="letters",axis="seed",values=[41,42],
                     rowAxis="steps",rowValues=[8,12],base=dict(cfg=7))
        for invalid in [dict(prompt=" "),dict(base=dict(seed=-1)),dict(axis="denoise",values=[.4]),dict(file="x")]:
            try:
                app.spec(app.normalize(dict(request,**invalid)))
            except ValueError:
                continue
            raise AssertionError(invalid)
        first=app.start(request)
        cancelled=app.start(request)
        app.stop(app.JOBS[cancelled])
        app.JOBS.clear()
        app.load()
        assert app.JOBS[first]["status"]=="queued"
        assert app.JOBS[cancelled]["status"]=="cancelled"
        orders=[]
        entered=threading.Event()
        release=threading.Event()
        worker.api=lambda route:dict(queue_running=[],queue_pending=[])
        worker.runtime_info=lambda: {}
        def submit(path,i,g,ctx):
            assert ctx["parent"] is None and ctx["parent_sha256"] is None
            assert g["4"]["class_type"]=="EmptyLatentImage"
            assert g["2"]["inputs"]["text"]==request["prompt"] and g["3"]["inputs"]["text"]=="letters"
            assert g["5"]["inputs"]["cfg"]==7
            orders.append((path.name,i))
            if path.name==first:
                entered.set()
                assert release.wait(5)
            target=path/f"images/{i:03d}.png"
            Image.new("RGB",(16,16)).save(target)
            return target
        worker.lab.submit=submit
        shutdown=threading.Event()
        thread=threading.Thread(target=worker.serve_queue,args=(shutdown,),daemon=True)
        thread.start()
        assert entered.wait(5)
        assert queue.online(app.STORE)
        try:
            worker.serve_queue()
        except BlockingIOError:
            pass
        else:
            raise AssertionError("Duplicate worker admitted")
        app.JOBS.clear()
        app.FILES.clear()
        app.load()
        assert app.JOBS[first]["status"]=="running"
        try:
            app.stop(app.JOBS[first],True)
        except ValueError:
            pass
        else:
            raise AssertionError("Stale queued cancellation")
        second=app.start(request)
        failed=app.start(request)
        final=app.start(request)
        assert app.JOBS[second]["status"]=="queued"
        app.stop(app.JOBS[first])
        original=worker.fresh_graph
        def simulate(j,x):
            if j["id"]==failed:
                raise ValueError("simulated worker failure")
            return original(j,x)
        worker.fresh_graph=simulate
        worker.traceback.print_exc=lambda: None
        release.set()
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            app.refresh()
            with app.LOCK:
                if app.JOBS[final]["status"]=="complete":
                    break
            time.sleep(.02)
        shutdown.set()
        thread.join(3)
        assert not thread.is_alive() and not queue.online(app.STORE)
        assert orders==[(first,0)]+[(k,i) for k in (second,final) for i in range(4)],orders
        assert app.JOBS[first]["status"]=="stopped"
        assert app.JOBS[failed]["status"]=="failed"
        record=json.loads((app.STORE.output/final/"field.json").read_text())
        assert record["status"]=="complete" and record["parentRun"] is None
        assert [(x["params"]["steps"],x["params"]["seed"]) for x in record["images"]]==[(8,41),(8,42),(12,41),(12,42)]
        ref=app.resolve("http://"+app.HOST+app.URL+"?run="+final)
        assert len(ref["images"])==4 and len(ref["lineage"])==1
        orphan=app.start(request)
        assert queue.claim(app.STORE,"test")["id"]==orphan
        queue.recover(app.STORE)
        app.refresh()
        assert app.JOBS[orphan]["status"]=="interrupted" and queue.claim(app.STORE,"test") is None
        print("Prompt fields, queue recovery, FIFO, cancellation, stop and failure isolation passed")


if __name__=="__main__":
    verify()
