"""Run with unprivileged Linux Python. All sockets, users and art are disposable."""
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from urllib.parse import urljoin

from host_auth import HostAuth


class LocalHTTP(http.client.HTTPConnection):
    def connect(self):
        self.sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        self.sock.settimeout(8)
        self.sock.connect(self.host)


def run():
    uid=os.getuid()
    assert uid>0, "Run as a non-root host user"
    host="studio.example.test"
    origin="https://"+host
    now=[10]
    auth=HostAuth(origin,{str(uid):"artist"},lambda:now[0])
    def grant(action):
        a,b=socket.socketpair()
        with a,b:
            b.sendall(action.encode("ascii"))
            return auth.command(a)
    assert grant("studio bob")=="denied"
    auth.accounts={str(uid+1):"artist"}
    assert grant("studio")=="denied"
    auth.accounts={str(uid):"artist"}
    old=grant("studio")
    now[0]+=121
    assert not auth.redeem(dict(code=old))
    token=auth.redeem(dict(code=grant("preview")))
    assert token
    now[0]+=901
    assert not auth.identify("__Host-sc="+token)

    project=Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        src=root/"app"
        # Exercise only the explicit source allowlist shipped in the container.
        for line in (project/"deploy/Dockerfile.dockerignore").read_text().splitlines():
            if line.startswith("!"):
                rel=Path(line[1:])
                (src/rel).parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(project/rel,src/rel)
        config=root/"config.json"
        config.write_text(json.dumps(dict(origin=origin,accounts={str(uid):"artist"})))
        sock=root/"sockets"
        sock.mkdir(mode=0o700)
        data=root/"data"
        def cli(op):
            return subprocess.check_output([sys.executable,project/"scripts/studio_access.py",op,
                "--socket",str(sock/"accounts.sock")],cwd=src,text=True).splitlines()[-1]
        def call(path,body=None,cookie="",nonce="",status=200,extra=None):
            c=LocalHTTP(str(sock/"studio.sock"))
            h={"Host":host,"Origin":origin,"X-Field":"1","Content-Type":"application/json",
               "Cookie":cookie,"X-Studio":nonce,**(extra or {})}
            c.request("GET" if body is None else "POST",path,json.dumps(body) if body is not None else None,h)
            r=c.getresponse()
            out=r.read()
            c.close()
            assert r.status==status,(path,r.status,status,out[:120])
            return out,r.headers
        def login(scope):
            code=cli(scope)
            _,h=call("/api/login",dict(code=code),status=204)
            assert "Secure; HttpOnly; SameSite=Strict" in h["Set-Cookie"]
            cookie=h["Set-Cookie"].split(";")[0]
            call("/api/login",dict(code=code),status=401)
            page,_=call("/diffusion-experiments/field-guide/studio.html",cookie=cookie)
            state=json.loads(re.search(rb"window.shadowStudio=(.*?)</script>",page)[1])
            assert state["user"]=="artist" and state["readonly"]==(scope=="preview")
            return cookie,state["session"]
        def launch():
            env={k:v for k,v in os.environ.items() if not k.startswith(("SHADOW_","CURIOSITIES_"))}
            p=subprocess.Popen([sys.executable,"scripts/hosted_server.py","--config",str(config),
                "--data",str(data),"--sockets",str(sock)],cwd=src,env=env)
            for _ in range(150):
                if (sock/"studio.sock").exists() and p.poll() is None:
                    return p
                if p.poll() is not None:
                    raise RuntimeError("Server did not start")
                time.sleep(.1)
            p.terminate()
            raise TimeoutError("Studio startup")
        p=launch()
        try:
            assert b"Studio access code" in call("/")[0]
            call("/api/fields",status=401,extra={"Ugreen-User-ID":str(uid),"X-Forwarded-User":"artist"})
            call("/api/login",{"user":"artist","password":"unused"},status=401)
            call("/api/login",{},status=403,extra={"Origin":"https://other.example.test"})
            call("/",status=403,extra={"Host":"127.0.0.1:8191"})
            session,nonce=login("studio")
            call("/api/fields",cookie=session,status=401)
            catalog=call("/diffusion-experiments/field-guide/catalog.js",cookie=session)[0]
            seed=json.loads(catalog.split(b"=",1)[1])["seedplates"][0]
            item=dict(file=seed["file"],hash=seed["hash"])
            result=json.loads(call("/api/print",dict(item,action="save",settings=dict(
                plate=dict(family="orbit"),palette="Orchid")),session,nonce)[0])
            assert result["url"].startswith(origin+"/")
            field=json.loads(call("/api/resolve",dict(url=result["url"]),session,nonce)[0])
            assert field["lineage"][0]["studio"]=="host:user:artist"
            image=field["image"]
            call("/api/share",dict(file=image["file"],hash=image["hash"]),session,nonce)
            assert len(json.loads(call("/shared/api/fields",None,session,nonce)[0]))==1
            preview,view=login("preview")
            assert len(json.loads(call("/api/fields",None,preview,view)[0]))==1
            media=urljoin("/diffusion-experiments/field-guide/field.html",image["file"])
            assert call(media,None,preview)[0].startswith(b"\x89PNG")
            call(media,status=401)
            sample=dict(item,action="thumb",settings=dict(plate=dict(family="orbit"),palette="Orchid"))
            assert call("/api/print",sample,preview,view)[0].startswith(b"\x89PNG")
            call("/api/print",dict(sample,action="save"),preview,view,403)
            for op in ["start","stop","draft","share","collect","print","construction"]:
                call("/api/"+op,{},preview,view,403)
            call("/shared/api/logout",{},preview,view,204)
            call("/api/fields",None,preview,view,401)
            layer=dict(kind="polygon",x=.5,y=.5,radius=.37,turn=0,sides=7,weight=2,opacity=.9,ink="gold")
            drawing=dict(item,layers=[dict(layer,kind="circle"),layer],index=1,axis="sides")
            call("/api/construction",dict(drawing,index=0),session,nonce,400)
            url=json.loads(call("/api/construction",drawing,session,nonce)[0])["url"]
            drawings=json.loads(call("/api/resolve",dict(url=url),session,nonce)[0])["images"]
            assert len({x["hash"] for x in drawings})==8
            assert all(x["construction"][0]==drawing["layers"][0] for x in drawings)
            assert drawings[0]["construction"][1]==layer
            cli("revoke")
            call("/api/fields",None,session,nonce,401)
            p.terminate()
            assert p.wait(5)==0
            assert not list(sock.iterdir())
            key=os.urandom(32).hex()
            (data/".workers.json").write_text(json.dumps(dict(keys={
                "remote":hashlib.sha256(key.encode()).hexdigest()},admins=["artist"])))
            p=launch()
            call("/api/fields",None,session,nonce,401)
            session,nonce=login("studio")
            assert len(json.loads(call("/api/fields",None,session,nonce)[0]))==2
            assert len(json.loads(call("/shared/api/fields",None,session,nonce)[0]))==1
            call("/shared"+media,None,session,nonce,404)
            from render_pool import DIGEST
            packet=dict(op="poll",state="ready",lab=True,depth=0,digest=DIGEST,protocol=1)
            call("/render/v1",packet,status=403,extra={"X-Worker":"remote","X-Render-Key":key})
            def poll(token,expected):
                c=LocalHTTP(str(sock/"studio.sock"))
                c.request("POST","/render/v1",json.dumps(packet),{"Host":host,"Content-Type":"application/json",
                          "X-Worker":"remote","X-Render-Key":token})
                response=c.getresponse()
                assert response.status==expected
                return json.loads(response.read())
            poll("unregistered",403)
            spec=dict(mode="prompt",prompt="A brass sundial",target="remote",axis="seed",values=[1])
            field=json.loads(call("/api/start",spec,session,nonce)[0])["id"]
            claim=poll(key,200)
            assert claim["recipe"]["id"]==field and "author" not in claim["recipe"]
            detail=json.loads(call("/api/worker?detail=1",None,session,nonce)[0])
            assert detail["workers"][0]["job"]==field
            assert claim["attempt"].encode() not in call("/api/fields",None,session,nonce)[0]
            preview,view=login("preview")
            call("/api/worker?detail=1",None,preview,view,403)
            print("Verified pull authentication, pinned claim and administrator worker view")
        finally:
            p.terminate()
            p.wait(5)
        config.write_text(json.dumps(dict(origin=origin,accounts={str(uid+1):"artist"})))
        failed=subprocess.run(p.args,cwd=src,timeout=8,capture_output=True)
        assert failed.returncode and b"account reassignment" in failed.stderr
        print("Verified OS peer, login, expiry, replay rejection, private and shared fields, preview, revocation, restart and account binding.")


if __name__=="__main__":
    run()
