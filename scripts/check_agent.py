"""Exercise the hosted agent protocol using disposable art, sessions and loopback HTTP."""
import http.client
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
from render_pool import Pool
from storage import FieldStorage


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
    for path in ("/shared/api/fields","/api/worker?detail=1","/api/storage","/"):
        call(agent,status=403,path=path)
    for action in ("start","stop","share","agent","collect","work","assistant","design","logout"):
        call(agent,{},403,"/api/"+action)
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
        assert len(fields)==1
        choice=client.execute("resolve",fields[0]["url"])["images"][0]["url"]
        image=client.execute("resolve",link)["image"]
        assert client.execute("resolve",choice)["image"]["hash"]==image["hash"]
        output=root/"copy.png"
        assert client.execute("image",link,output=output)["hash"]==image["hash"]
        assert output.read_bytes()==app.STORE.media(image["file"]).read_bytes()
        recipe=dict(mode="evolve",axis="denoise",values=[.3,.5])
        assert client.execute("plan",link,recipe)["count"]==2
        draft=client.execute("draft",link,recipe)["url"]
        assert call(artist,dict(url=draft),path="/api/resolve")["draft"]["values"]==[.3,.5]
        assert len(app.JOBS)==2
        call(artist,dict(grant,render=True))
        job=client.execute("start",draft)
        assert client.execute("status",job["id"])["status"]=="queued"
        assert app.JOBS[job["id"]]["studio"]=="host:user:artist"
        assert app.JOBS[job["id"]]["parentHash"]==image["hash"]
        call(agent,{},403,"/api/share")
        call(agent,{},403,"/shared/api/start")
    call(artist,dict(action="revoke"))
    call(agent,status=401)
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
    print("Agent pairing, isolation, draft round trip, simulated queue and revocation passed.")
