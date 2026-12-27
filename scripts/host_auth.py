"""Host-only account grants. No identity headers or password collection."""
from dataclasses import dataclass, replace
from http.cookies import SimpleCookie, CookieError
import hashlib
import re
import secrets
import socket
import struct
import threading
import time
from urllib.parse import urlsplit

COOKIE = "__Host-sc"
ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
SCOPES = {"preview": 900, "studio": 28800}


def peer_uid(conn):
    if hasattr(socket,"SO_PEERCRED"):
        raw=conn.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,struct.calcsize("3i"))
        return struct.unpack("3i",raw)[1]
    if hasattr(conn,"getpeereid"):
        return conn.getpeereid()[0]
    raise RuntimeError("This host lacks a supported local account provider")


@dataclass(frozen=True)
class Grant:
    user: str
    scope: str
    expires: float
    nonce: str


class HostAuth:
    def __init__(self,origin,accounts,clock=time.monotonic):
        u=urlsplit(origin)
        if (u.scheme!="https" or not u.hostname or origin!="https://"+u.netloc
            or not re.fullmatch(r"[a-zA-Z0-9.-]+(:[0-9]+)?",u.netloc) or u.port==0):
            raise ValueError("Set an exact HTTPS origin without a path")
        if (not accounts or not isinstance(accounts,dict)
            or not all(re.fullmatch(r"[1-9][0-9]{0,9}",uid) and
                       re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,47}",user)
                       for uid,user in accounts.items())
            or len(set(accounts.values()))!=len(accounts)):
            raise ValueError("Map each non-root UID to one unique permanent studio ID")
        self.origin=origin
        self.host=u.netloc
        self.accounts=dict(accounts)
        self.clock=clock
        self.codes={}
        self.sessions={}
        self.agents={}
        self.activity={}
        self.lock=threading.Lock()

    def purge(self):
        for table in (self.codes,self.sessions):
            for key in [k for k,v in table.items() if v.expires<=self.clock()]:
                del table[key]
        live={s.nonce for s in self.sessions.values()}
        for user,grant in list(self.agents.items()):
            if grant.nonce not in live or grant.expires<=self.clock():
                del self.agents[user]

    def manage_agent(self,session,data):
        """One personal grant per artist, bounded by the approving browser session."""
        with self.lock:
            self.purge()
            if session.scope!="studio" or session not in self.sessions.values():
                raise ValueError("Sign in to your personal studio.")
            user=session.user
            if data=={"action":"revoke"}:
                self.agents.pop(user,None)
            elif isinstance(data,dict) and data.get("action")=="permissions":
                grant=self.agents.get(user)
                if (not grant or set(data)!={"action","render","library","ending"}
                        or data["ending"]!=grant.code[-6:]
                        or any(type(data[k]) is not bool for k in ("render","library"))):
                    raise ValueError("Refresh agent access.")
                self.agents[user]=replace(grant,scope="render" if data["render"] else "draft",
                                          library=data["library"])
            elif data!={"action":"status"}:
                if (not isinstance(data,dict) or set(data)-{"library"}!={"action","code","render"}
                        or type(data.get("library",False)) is not bool
                        or data["action"]!="pair" or type(data["render"]) is not bool
                        or not isinstance(data["code"],str)
                        or not re.fullmatch("[a-f0-9]{32}",data["code"])):
                    raise ValueError("Check the pairing code.")
                self.agents[user]=AgentGrant(user,"render" if data["render"] else "draft",
                    min(session.expires,self.clock()+3600),session.nonce,data["code"],data.get("library",False))
                self.activity[user]=[]
            grant=self.agents.get(user)
            if not grant:
                return {"active":False}
            return dict(active=True,library=grant.library,activity=self.activity.get(user,[]),scope=grant.scope,ending=grant.code[-6:],
                        seconds=max(0,int(grant.expires-self.clock())))

    def record(self,grant,path):
        with self.lock:
            if self.agents.get(grant.user)==grant:
                action=path[5:] if path.startswith("/api/") else "media"
                event=dict(action=action,time=int(time.time()))
                self.activity[grant.user]=(self.activity.get(grant.user,[])+[event])[-8:]

    def identify_agent(self,header):
        match=re.fullmatch(r"Bearer sc1\.([a-z0-9][a-z0-9._-]{0,47})\.([a-f0-9]{64})",header)
        if not match:
            return None
        code=hashlib.sha256(header[7:].encode("ascii")).hexdigest()[:32]
        with self.lock:
            self.purge()
            grant=self.agents.get(match[1])
            if grant and secrets.compare_digest(grant.code,code):
                return grant

    def command(self,conn):
        # Only the OS supplies the UID. Protocol accepts exactly one operation.
        user=self.accounts.get(str(peer_uid(conn)))
        if not user:
            return "denied"
        op=conn.recv(32).decode("ascii").strip()
        with self.lock:
            self.purge()
            if op=="revoke":
                for table in (self.codes,self.sessions):
                    for k in [k for k,v in table.items() if v.user==user]:
                        del table[k]
                return "revoked"
            if op not in SCOPES:
                return "denied"
            for k in [k for k,v in self.codes.items() if v.user==user and v.scope==op]:
                del self.codes[k]
            code="".join(secrets.choice(ALPHABET) for _ in range(16))
            self.codes[hashlib.sha256(code.encode()).digest()]=Grant(user,op,self.clock()+120,"")
            return "-".join(code[i:i+4] for i in range(0,len(code),4))

    def redeem(self,data):
        if not isinstance(data,dict) or set(data)!={"code"} or not isinstance(data["code"],str):
            return None
        code=data["code"].strip().replace("-","").upper()
        with self.lock:
            self.purge()
            entry=self.codes.pop(hashlib.sha256(code.encode()).digest(),None)
            if not entry:
                return None
            token=secrets.token_urlsafe(32)
            self.sessions[token]=Grant(entry.user,entry.scope,self.clock()+SCOPES[entry.scope],secrets.token_hex(16))
            return token

    def identify(self,header,logout=False):
        cookies=SimpleCookie()
        try:
            cookies.load(header)
        except CookieError:
            return None
        if COOKIE not in cookies:
            return None
        token=cookies[COOKIE].value
        with self.lock:
            self.purge()
            return self.sessions.pop(token,None) if logout else self.sessions.get(token)


@dataclass(frozen=True)
class AgentGrant(Grant):
    code: str
    library: bool=False
