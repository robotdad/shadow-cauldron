"""Hosted studio. A TLS proxy owns the HTTP socket. No workstation or SMB listener."""
import argparse
import json
import os
import re
from pathlib import Path
import signal
import socketserver
import threading
from urllib.parse import urlsplit

import field_server as app
from render_pool import Pool
from host_auth import COOKIE, HostAuth
from storage import FieldStorage
from studios import Studio


class Handler(app.Handler):
    def log_request(self,code="-",size="-"):
        # Recipes, prompts and draft links may appear in query strings.
        self.log_message("%s %s",self.command,code)

    def address_string(self):
        return "proxy"

    def dispatch(self,post=False):
        auth=self.server.auth
        if self.headers.get_all("Host")!=[auth.host]:
            return self.send_error(403)
        if "Authorization" in self.headers:
            return self.agent_request(post)
        if post and self.path=="/render/v1":
            name=self.headers.get("X-Worker","")
            if (self.headers.get("Origin") or self.headers.get("Cookie") or
                    self.headers.get("Content-Type")!="application/json" or
                    not app.RENDER.authorize(name,self.headers.get("X-Render-Key",""))):
                return self.reply({"error":"Denied"},403)
            try:
                length=int(self.headers.get("Content-Length",0))
                if not 0<length<=40*1024*1024:
                    return self.reply({},413)
                return self.reply(app.RENDER.handle(name,json.loads(self.rfile.read(length))))
            except (KeyError,TypeError,ValueError,IndexError,OSError,AttributeError):
                return self.reply({"error":"Rejected worker request"},409)
        if post and (self.headers.get_all("Origin")!=[auth.origin] or
                     self.headers.get_all("Content-Type")!=["application/json"] or
                     self.headers.get_all("X-Field")!=["1"]):
            return self.send_error(403)
        if post and self.path=="/api/login":
            try:
                size=int(self.headers.get("Content-Length","0"))
                token=auth.redeem(json.loads(self.rfile.read(size))) if 0<size<=256 else None
            except (ValueError,TypeError,UnicodeError):
                token=None
            if not token:
                return self.reply(dict(error="Invalid or expired code."),401)
            return self.set_session(token)
        logout=post and self.path in ("/api/logout", "/shared/api/logout")
        identity=auth.identify(self.headers.get("Cookie",""),logout)
        if logout:
            return self.set_session("")
        if not identity:
            route=urlsplit(self.path).path
            if not post and (route.endswith(".html") or route in ("/","/shared/")):
                return self.send_bytes((app.HOME/"pair.html").read_bytes(),"text/html; charset=utf-8")
            return self.reply(dict(error="Sign in to this host."),401)
        shared=self.path.startswith("/shared/")
        if shared:
            self.path=self.path[len("/shared"):]
        if (post or self.path.startswith(("/api/fields","/api/ideas","/api/favorites"))) and self.headers.get_all("X-Studio")!=[identity.nonce]:
            return self.reply(dict(error="Reload after changing accounts."),401)
        if post and not shared and self.path=="/api/agent":
            if identity.scope!="studio":
                return self.reply(dict(error="Sign in to your personal studio."),403)
            try:
                size=int(self.headers.get("Content-Length","0"))
                if not 0<size<=256:
                    raise ValueError
                result=auth.manage_agent(identity,json.loads(self.rfile.read(size)))
            except (ValueError,TypeError):
                return self.reply(dict(error="Check the pairing request."),400)
            return self.reply(result)
        sc=Studio(identity.user,shared,auth.host,identity.nonce,"host",identity.scope=="preview")
        return self.serve_studio(sc,post)

    def agent_request(self,post):
        # The personal-login proxy forwards an empty session cookie for CLI calls.
        auth=self.server.auth
        headers=self.headers
        if (len(headers.get_all("Authorization"))!=1 or "Origin" in headers
                or "X-Studio" in headers or "Sec-Fetch-Site" in headers
                or any(c not in ("",COOKIE+"=") for c in headers.get_all("Cookie",[]))):
            return self.reply(dict(error="Use a separate agent session."),403)
        grant=auth.identify_agent(headers["Authorization"])
        if not grant:
            return self.reply(dict(error="Pair the client in your personal studio."),401)
        if post:
            if headers.get_all("Content-Type")!=["application/json"] or headers.get_all("X-Field")!=["1"]:
                return self.reply(dict(error="Expected a field request."),403)
            allowed=self.path in {"/api/resolve","/api/plan","/api/draft"}
            if grant.library and self.path in {"/api/library","/api/collection-preview","/api/collect"}:
                allowed=True
            if grant.scope=="render" and self.path=="/api/start":
                allowed=True
        elif self.command=="GET" and self.path=="/api/agent":
            return self.reply(dict(user=grant.user,scope=grant.scope,library=grant.library,
                                   seconds=max(0,int(grant.expires-auth.clock()))))
        else:
            allowed=self.path in {"/api/fields","/api/worker","/api/ideas","/api/favorites"} or re.fullmatch(
                r"/diffusion-experiments/runs/fields/(?:field-[a-f0-9]{12}|seedplates)/images/[a-zA-Z0-9_-]+\.(?:png|jpg|mp4)",
                self.path)
        if not allowed:
            return self.reply(dict(error="Outside this personal agent grant."),403)
        auth.record(grant,self.path)
        return self.serve_studio(Studio(grant.user,False,auth.host,"","host"),post)

    def set_session(self,token):
        self.send_response(204)
        suffix="" if token else "; Max-Age=0"
        self.send_header("Set-Cookie",f"{COOKIE}={token}; Secure; HttpOnly; SameSite=Strict; Path=/{suffix}")
        self.end_headers()


class Issuer(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(3)
        try:
            answer=self.server.auth.command(self.request)
            self.request.sendall(answer.encode("ascii"))
        except (UnicodeError,OSError):
            return


def initialize(data, accounts):
    data=Path(data).resolve()
    if app.CONFIGURATION or data==app.ROOT:
        raise ValueError("Use a clean hosted checkout without workstation settings")
    data.mkdir(exist_ok=True,parents=True)
    if data.stat().st_uid!=os.geteuid() or data.stat().st_mode&0o077:
        raise PermissionError("Hosted data must be private to the service (0700)")
    marker=data/".hosted-studio-v1"
    bindings=data/"bindings.json"
    if not marker.exists():
        if any(data.iterdir()):
            raise ValueError("Choose an empty dedicated hosted data directory")
        bindings.write_text("{}",encoding="utf8")
        marker.touch(exist_ok=False)
    # Retain retired bindings so config edits cannot silently transfer artwork.
    previous=json.loads(bindings.read_text(encoding="utf8"))
    for uid,user in accounts.items():
        if previous.get(uid)==user:
            continue
        if uid in previous or user in previous.values():
            raise ValueError("Hosted account reassignment requires an explicit migration")
    if previous != previous | accounts:
        pending=data/"bindings.tmp"
        pending.write_text(json.dumps(previous | accounts),encoding="utf8")
        pending.replace(bindings)
    app.STORE=FieldStorage(data,{})
    app.STORE.local.mkdir(exist_ok=True,parents=True)
    app.JOBS.clear()
    app.FILES.clear()
    for path in app.STORE.manifests():
        j=app.queue.read(app.STORE,path.parent.name)
        if not j.get("studio","").startswith("host:"):
            raise ValueError("Non-hosted field in hosted library")
        app.remember(j)
    for x in app.sharing.starters(app.STORE):
        app.FILES[x["file"]]=dict(x,k="seedplates")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config",type=Path,required=True)
    parser.add_argument("--data",type=Path,required=True)
    parser.add_argument("--sockets",type=Path,required=True)
    args=parser.parse_args()
    config=json.loads(args.config.read_text(encoding="utf8"))
    if set(config)!={"origin","accounts"}:
        parser.error("Only origin and accounts are supported")
    auth=HostAuth(config["origin"],config["accounts"])
    os.umask(0o077)
    initialize(args.data,auth.accounts)
    registry=args.data/".workers.json"
    workers=json.loads(registry.read_text()) if registry.exists() else {}
    app.RENDER=Pool(app,workers.get("keys",{}))
    app.RENDER.admins=set(workers.get("admins",[])) & set(auth.accounts.values())
    def sweep():
        import time
        while True:
            time.sleep(15)
            with app.LOCK:
                app.RENDER.expire()
    threading.Thread(target=sweep,daemon=True).start()
    # Dedicated service-owned directory. Never unlink a live or unknown socket.
    base=args.sockets.resolve(strict=True)
    if base.stat().st_uid!=os.geteuid() or base.stat().st_mode&0o022:
        raise PermissionError("Socket directory must be owned by the service and writable only by it")
    def stop(*_):
        raise SystemExit(0)
    signal.signal(signal.SIGTERM,stop)
    paths=[]
    try:
        with socketserver.UnixStreamServer(str(base/"accounts.sock"),Issuer) as issuer:
            paths.append(base/"accounts.sock")
            issuer.auth=auth
            # Members of the service group only. Each request still needs a listed peer UID.
            paths[-1].chmod(0o660)
            with socketserver.ThreadingUnixStreamServer(str(base/"studio.sock"),Handler) as web:
                paths.append(base/"studio.sock")
                web.auth=auth
                paths[-1].chmod(0o660)
                threading.Thread(target=issuer.serve_forever,daemon=True).start()
                print("Hosted studio ready for TLS proxy",flush=True)
                web.serve_forever()
    finally:
        for path in paths:
            path.unlink(missing_ok=True)


if __name__=="__main__":
    main()
