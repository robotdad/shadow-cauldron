"""Two temporary accounts, real loopback requests and CPU branches. No NAS or GPU."""
import http.client
import json
from pathlib import Path
import tempfile
import threading
from urllib.parse import urljoin
from PIL import Image
import field_server as app
import field_worker as worker
import field_queue as queue
import studios
from storage import FieldStorage


def verify():
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        app.STORE=FieldStorage(root,{})
        app.STORE.local.mkdir(parents=True)
        worker.STORE=FieldStorage(root,{})
        worker.RUNTIME=worker.FORGE=root
        (queue.spool(app.STORE)/"configured").touch()
        (root/"main.py").touch()
        (root/worker.lab.MODEL).touch()
        studios.USERS=["alice","bob"]
        studios.authenticate=lambda n,p: p=="fake"
        for x in app.sharing.starters(app.STORE):
            app.FILES[x["file"]]=dict(x,k="seedplates")
        server=app.ThreadingHTTPServer(("127.0.0.1",0),app.Handler)
        server.members=True
        threading.Thread(target=server.serve_forever,daemon=True).start()
        sessions={}
        def call(user,path,data=None,status=200,raw=False):
            conn=http.client.HTTPConnection(*server.server_address,timeout=12)
            cookie,sid=sessions.get(user,("",""))
            headers={"Host":studios.MEMBERS,"Origin":"http://"+studios.MEMBERS,
                "X-Field":"1","X-Studio":sid,"Cookie":cookie,"Content-Type":"application/json"}
            conn.request("POST" if data is not None else "GET",path,json.dumps(data) if data is not None else None,headers)
            r=conn.getresponse()
            body=r.read()
            conn.close()
            assert r.status==status,(r.status,body[:120])
            if path=="/api/login" and status==204:
                cookie=r.getheader("Set-Cookie").split(";")[0]
                sessions[user]=(cookie,studios.identify(cookie,False).session)
            return body if raw or not body else json.loads(body)
        try:
            call("", "/api/fields",status=401)
            call("", "/api/login",dict(user="nobody",password="fake"),403)
            for user in studios.USERS:
                call(user,"/api/login",dict(user=user,password="fake"),204)
            field=app.URL
            assert b"seedplates" in call("bob",field.replace("field.html","catalog.js"),raw=True)
            assert b"shadowStudio" in call("bob",field,raw=True)
            seed=next(iter(app.FILES.values()))
            def branch(name,item,scope=""):
                return call(name,scope+"/api/print",dict(action="save",file=item["file"],hash=item["hash"],
                    settings=dict(plate=dict(family="orbit"),palette="Orchid")))["id"]
            def asset(key):
                return app.JOBS[key]["images"][0]
            private=branch("alice",seed)
            a=asset(private)
            for tool, state in [("design", dict(mask="sample", prompt="Dye the silk")),
                                ("motion", dict(frames=[a["file"]], prompt="Lift the silk"))]:
                draft_id = ("d" if tool == "design" else "a") * 32
                call("alice", "/api/work", dict(action="save", id=draft_id, version=0,
                     title=tool, file=a["file"], tool=tool, state=state))
                request = dict(action="open", id=draft_id)
                assert call("alice", "/api/work", request)["state"] == state
                call("bob", "/api/work", request, 400)
                call("alice", "/shared/api/work", request, 400)
            assert not call("bob","/api/fields")
            ref=dict(file=a["file"],hash=a["hash"])
            for k in ("file","meta","thumb"):
                path=urljoin(field,a[k])
                call("alice",path,raw=True)
                call("bob",path,status=404,raw=True)
                call("alice","/shared"+path,status=404,raw=True)
            call("bob","/api/resolve",dict(url="http://"+studios.MEMBERS+field+"?run="+private),400)
            call("bob","/api/share",ref,400)
            call("bob","/api/collection-preview",ref,400)
            call("bob","/api/print",dict(ref,action="save"),400)
            shared=call("alice","/api/share",ref)["id"]
            whole=call("bob","/api/share",dict(run="seedplates",count=6,prompt="Seasons"))
            assert whole["count"]==6
            shared_rows=call("bob","/shared/api/fields")
            assert len(shared_rows)==2 and private not in str(shared_rows)
            x=asset(shared)
            assert not x["prompt"] and x["hash"]!=a["hash"]
            with Image.open(app.STORE.media(x["file"])) as im:
                assert not im.info
            assert call("bob","/shared"+urljoin(field,x["file"]),raw=True)
            call("bob",urljoin(field,x["file"]),status=404,raw=True)
            for name in studios.USERS:
                key=branch(name,x,"/shared")
                assert app.JOBS[key]["author"]==name and app.JOBS[key]["parent"]==x["file"]
            args=dict(mode="evolve",file=x["file"],hash=x["hash"],prompt="Test",axis="seed",values=[2])
            draft=call("bob","/shared/api/draft",args)
            call("alice","/shared/api/resolve",draft,400)
            call("bob","/shared/api/resolve",draft)
            job=call("bob","/shared/api/start",args)
            call("alice","/shared/api/stop",job,400)
            call("bob","/shared/api/stop",job)
            # Exercise Evolve with a simulated worker, then reload from disk.
            app.comp.RUNTIME=root
            worker.api=lambda route:dict(queue_running=[],queue_pending=[])
            worker.runtime_info=lambda: {}
            def submit(path,i,graph,ctx):
                assert graph["2"]["inputs"]["text"]=="Test"
                assert ctx["parent"]==x["file"]
                out=path/f"images/{i:03d}.png"
                Image.new("RGB",(32,32)).save(out)
                return out
            worker.lab.submit=submit
            key=call("alice","/shared/api/start",args)["id"]
            worker.work(queue.claim(worker.STORE,"test"))
            app.refresh()
            assert app.JOBS[key]["status"]=="complete"
            assert asset(key)["prompt"]=="Test"
            app.JOBS.clear()
            app.FILES.clear()
            app.HOME=root/"field-guide"
            app.HOME.mkdir()
            (app.HOME/"catalog.js").write_text("const studies={}")
            app.load()
            assert app.JOBS[key]["studio"]=="shared"
            assert app.JOBS[private]["studio"]=="user:alice"
            url="http://"+studios.MEMBERS+"/shared"+field+"?run="+key
            chain=call("bob","/shared/api/resolve",dict(url=url))["lineage"]
            assert [j["id"] for j in chain]==[shared,key]
            assert not call("bob","/api/fields")
            call("bob","/api/logout",{},204)
            call("bob","/shared/api/fields",status=401)
            print("Session, private media, drafts, sharing, CPU branches and queue ownership passed")
        finally:
            server.shutdown()
            server.server_close()


if __name__=="__main__":
    verify()
