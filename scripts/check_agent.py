"""Exercise the hosted agent protocol using disposable art, sessions and loopback HTTP."""
import base64
import http.client
import io
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import tempfile
import threading
from unittest.mock import patch
from urllib.parse import urljoin

import agent_client as cli
import field_server as app
from host_auth import COOKIE, Grant, HostAuth
from hosted_server import Handler
from PIL import Image, PngImagePlugin
from render_pool import DIGEST, Pool, digest
from storage import FieldStorage


def simulated_first_take(job_id):
    packet=app.RENDER.handle("test",dict(op="poll",state="ready",depth=0,digest=DIGEST,protocol=1))
    recipe=packet["recipe"]
    assert recipe["id"]==job_id and recipe["parentHash"] is None
    assert recipe["prompt"]=="Moonlit station" and "concept" not in recipe
    assert "source" not in recipe and "png" not in recipe
    claim=dict(id=job_id,attempt=packet["attempt"])
    for index,changes in enumerate(app.cells(recipe)):
        ctx=dict(study=job_id,changes=changes,parent_sha256=None,parameters={**recipe["base"],**changes})
        info=PngImagePlugin.PngInfo()
        info.add_text("experiment",json.dumps(dict(context=ctx,runtime=dict(checkpoint_sha256=DIGEST),generation_graph={})))
        buffer=io.BytesIO()
        Image.new("RGB",(768,768),(index,0,0)).save(buffer,format="PNG",pnginfo=info)
        raw=buffer.getvalue()
        app.RENDER.handle("test",dict(op="image",**claim,index=index,hash=digest(raw),
            png=base64.b64encode(raw).decode(),seconds=1,receipt="fixture"))
    assert app.RENDER.handle("test",dict(op="finish",**claim))["status"]=="complete"


class Quiet(Handler):
    def log_message(self,*args):
        pass


def check(server, root):
    now=[100]
    host="studio.example.test"
    origin="https://"+host
    auth=server.auth=HostAuth(origin,{"100":"artist","101":"other"},lambda:now[0])
    app.STORE=FieldStorage(root,{})
    app.STORE.local.mkdir(parents=True)
    app.RENDER=Pool(app,{"test":secrets.token_hex()})
    app.RENDER.admins={"artist"}
    for row in app.sharing.starters(app.STORE):
        app.FILES[row["file"]]=dict(row,k="seedplates")

    def browser(user,scope="studio"):
        sid=secrets.token_urlsafe(32)
        nonce=secrets.token_hex()
        auth.sessions[sid]=Grant(user,scope,now[0]+7200,nonce)
        return {"Cookie":COOKIE+"="+sid,"X-Studio":nonce,"Origin":origin}

    def call(headers,body=None,status=200,path="/api/agent"):
        conn=http.client.HTTPConnection(*server.server_address,timeout=10)
        h={"Host":host,"Content-Type":"application/json","X-Field":"1",**headers}
        conn.request("GET" if body is None else "POST",path,
                     None if body is None else json.dumps(body),h)
        r=conn.getresponse()
        data=r.read()
        conn.close()
        assert r.status==status,(path,r.status,status)
        return json.loads(data) if status==200 else None

    class Local(http.client.HTTPConnection):
        def __init__(self,netloc,timeout):
            assert netloc==host
            super().__init__(host,timeout=timeout)

        def connect(self):
            self.sock=self._create_connection(server.server_address,self.timeout)

    artist=browser("artist")
    other=browser("other")
    preview=browser("artist","preview")
    cli.PROFILE=root/".test-key"
    setup=cli.pair(origin,"artist")
    assert cli.connect(origin,"artist")==setup and setup["approvalUrl"].endswith("#agent=artist~"+setup["pairingCode"])
    client=cli.Client()
    agent={"Authorization":"Bearer "+client.token,"Cookie":COOKIE+"="}
    grant=dict(action="pair",code=setup["pairingCode"],render=False)
    call(agent,status=401)
    call(dict(artist,**{"X-Studio":"wrong"}),grant,401)
    call(preview,grant,403)
    call(artist,dict(grant,render="no"),400)
    call(other,grant)
    call(agent,status=401)
    assert call(artist,grant)["scope"]=="draft"
    assert call(agent)["user"]=="artist"
    call({"Authorization":"Bearer "+grant["code"]},status=401)
    call(dict(agent,Origin=origin),status=403)
    call(dict(agent,Cookie=artist["Cookie"]),status=403)
    for path in ("/shared/api/fields","/api/worker?detail=1","/api/storage","/",
                 "/shared/api/favorites","/api/favorites?user=other"):
        call(agent,status=403,path=path)
    for action in ("start","stop","share","agent","collect","work","favorite","favorites","assistant","design","logout"):
        call(agent,{},403,"/api/"+action)
    with patch.object(http.client,"HTTPSConnection",Local):
        assert not client.execute("fields") and not client.execute("ideas") and not client.execute("favorites")
        concept=dict(title="Last train",brief="Make waiting feel endless.",direction="Leave the platform empty.")
        recipe=dict(concept=concept,prompt="Station",axis="seed",values=[0,72],target="test")
        idea=client.execute("draft","prompt",recipe)["url"]
        assert client.execute("ideas")[0]["url"]==idea
        assert client.execute("plan",idea)["count"]==2
        assert client.execute("resolve",idea)["draft"]["target"]=="test"
        assert call(other,path="/api/ideas")==[]
        call(other,dict(url=idea),400,"/api/resolve")
        call(artist,dict(url=idea),400,"/shared/api/resolve")
        call(agent,dict(url=idea),403,"/api/start")
        call(agent,dict(url=idea,concept={"brief":"unvalidated"}),400,"/api/draft")
        version=call(artist,dict(url=idea,prompt="Moonlit station"),path="/api/draft")["url"]
        assert version!=idea and client.execute("resolve",idea)["draft"]["prompt"]=="Station"
        latest=next(row for row in client.execute("ideas") if row["url"]==version)
        assert latest["revision"]==2 and latest["previous"]==idea
        assert not app.JOBS
        call(artist,dict(grant,render=True))
        first=client.execute("start",version)
        simulated_first_take(first["id"])
        result=client.execute("resolve",first["url"])
        assert result["lineage"][0]["idea"]["revision"]==2
        assert len(result["images"])==2 and result["lineage"][0]["concept"]==concept
        branch=client.execute("draft",result["images"][1]["url"],dict(mode="evolve",axis="denoise",values=[.4]))
        assert client.execute("resolve",branch["url"])["lineage"][0]["concept"]==concept
        call(artist,grant)
    seed=next(iter(app.FILES.values()))
    def save(headers):
        return call(headers,dict(action="save",file=seed["file"],hash=seed["hash"],
                     settings=dict(plate=seed["plate"],palette="Orchid")),path="/api/print")["url"]
    link=save(artist)
    private=save(other)
    call(agent,dict(url=private),400,"/api/resolve")
    image=call(other,dict(url=private),path="/api/resolve")["image"]
    call(agent,status=404,path=urljoin(cli.PAGE,image["file"]))
    with patch.object(http.client,"HTTPSConnection",Local):
        assert client.execute("whoami")["scope"]=="draft"
        assert client.execute("worker")["configured"]
        fields=client.execute("fields")
        assert len(fields)==2
        source=next(row for row in fields if row["id"]!=first["id"])
        choice=client.execute("resolve",source["url"])["images"][0]["url"]
        image=client.execute("resolve",link)["image"]
        assert client.execute("resolve",choice)["image"]["hash"]==image["hash"]
        def star(headers,x,on=True,route="/api/work"):
            item=dict(file=x["file"],hash=x["hash"])
            call(headers,dict(action="favorite",items=[item],on=on),path=route)
        star(other,seed)
        star(artist,seed,route="/shared/api/work")
        assert client.execute("favorites")==[]
        call(preview,status=403,path="/api/favorites")
        call(artist,status=403,path="/shared/api/favorites")
        call(dict(artist,**{"X-Studio":"old"}),status=401,path="/api/favorites")
        star(artist,seed)
        star(artist,image)
        selected,starter=client.execute("favorites")
        assert selected["url"]==choice and selected["hash"]==image["hash"] and selected["added"]
        assert set(selected)=={"title","file","hash","run","url","added"}
        assert starter["run"]=="seedplates" and client.execute("resolve",starter["url"])["image"]["hash"]==seed["hash"]
        assert len(call(other,path="/api/favorites"))==1
        with patch.dict(app.JOBS[image["k"]],binned=True):
            assert client.execute("favorites")==[starter]
        with patch.dict(app.FILES[image["file"]],hash="changed"):
            assert client.execute("favorites")==[starter]
        call(agent,dict(action="favorite",items=[image],on=False),403,"/api/work")
        assert client.execute("favorites")==[selected,starter]
        star(artist,image,False)
        assert client.execute("favorites")==[starter]
        assert call(artist,dict(action="status"))["activity"][-1]["action"]=="favorites"
        output=root/"copy.png"
        assert client.execute("image",link,output=output)["hash"]==image["hash"]
        assert output.read_bytes()==app.STORE.media(image["file"]).read_bytes()
        recipe=dict(mode="evolve",axis="denoise",values=[.3,.5])
        assert client.execute("plan",link,recipe)["count"]==2
        draft=client.execute("draft",link,recipe)["url"]
        assert call(artist,dict(url=draft),path="/api/resolve")["draft"]["values"]==[.3,.5]
        assert len(app.JOBS)==3
        call(artist,dict(grant,render=True))
        job=client.execute("start",draft)
        assert client.execute("status",job["id"])["status"]=="queued"
        assert app.JOBS[job["id"]]["studio"]=="host:user:artist"
        assert app.JOBS[job["id"]]["parentHash"]==image["hash"]
        call(agent,{},403,"/api/share")
        call(agent,{},403,"/shared/api/start")
    settings="/api/settings"
    library="/api/library"
    call(agent,dict(action="connect"),403,settings)
    call(agent,dict(action="browse"),403,library)
    call(artist,dict(action="connect"),400,"/shared/api/settings")
    call(artist,dict(action="browse"),400,library)
    prefs=dict(action="preferences",target="test",sampler="heun",steps=12,guidance=5,count=8,motion="ltx")
    call(artist,dict(prefs,count=-1),400,settings)
    assert call(artist,prefs,path=settings)["count"]==8
    assert call(other,dict(action="read"),path=settings)["count"]==4
    assert call(agent,dict(mode="prompt",prompt="Clouds"),path="/api/plan")["count"]==8
    state=call(artist,dict(action="status"))
    assert state["activity"][-1]["action"]=="plan"
    permissions=dict(action="permissions",ending=state["ending"],render=False,library=True)
    assert call(artist,permissions)["seconds"]==state["seconds"]
    assert call(agent)["library"]
    call(agent,{},403,"/api/start")
    selection=dict(reference="one",asset="a",sha256=image["hash"])
    def bridge(sc,action,**data):
        assert sc.user=="artist"
        if action=="info":
            return dict(library="home",retained=1)
        assert data["library"]=="home"
        if action=="import":
            return dict(image=base64.b64encode(output.read_bytes()).decode(),title="One",observation="Quiet")
        if action=="collect":
            assert "Light" in data["note"] and "palette" in data["note"]
            return dict(status="complete")
        return dict(items=[selection])
    with patch.object(app.collect_art,"bridge",bridge):
        assert call(artist,dict(action="connect"),path=settings)["library"]=="home"
        assert call(artist,dict(action="test"),path=settings)["retained"]==1
        call(other,dict(action="browse"),400,library)
        assert call(agent,dict(action="browse"),path=library)["items"]==[selection]
        take=dict(action="import",role="palette",observation="Light",**selection)
        call(agent,dict(take,sha256="wrong"),400,library)
        result=call(agent,take,path=library)
        source=call(agent,dict(url=result["url"]),path="/api/resolve")
        assert source["creativeHistory"][0]["story"]["reference"]["role"]=="palette"
        call(other,dict(url=result["url"]),400,"/api/resolve")
        item=source["image"]
        assert call(agent,dict(file=item["file"],hash=item["hash"]),path="/api/collect")["status"]=="complete"
        assert call(agent,dict(url=result["url"],mode="evolve",axis="denoise",values=[.4]),path="/api/plan")["count"]==1
        call(artist,dict(action="disconnect"),path=settings)
        call(agent,dict(action="browse"),400,library)
    call(artist,dict(action="revoke"))
    call(agent,status=401)
    call(agent,status=401,path="/api/favorites")
    call(artist,grant)
    replacement=cli.pair(origin,"artist")
    call(artist,dict(grant,code=replacement["pairingCode"]))
    call(agent,status=401)
    call(artist,grant)
    now[0]+=3601
    call(agent,status=401)
    call(artist,grant)
    call(artist,{},204,"/api/logout")
    call(agent,status=401)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1",0),Quiet) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            check(server,Path(tmp))
        finally:
            server.shutdown()
            thread.join()
    print("Pairing, isolation, read-only favorites, idea revisions, simulated prompt results, branching and revocation passed.")
