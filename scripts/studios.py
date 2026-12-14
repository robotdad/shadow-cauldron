"""Request identity, NAS authentication and studio membership. No ambient SMB session."""
from contextvars import ContextVar
from dataclasses import dataclass
from http.cookies import SimpleCookie
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys
import threading
import time

from storage import CONFIGURATION

LOCAL = "127.0.0.1:8191"
MEMBERS = "localhost:8192"
CONFIG = CONFIGURATION.get("studios", {})
NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,47}")
OWNER = CONFIG.get("owner","local")
USERS = CONFIG.get("members", [])
NAS = CONFIG.get("nas","")
if (not isinstance(USERS,list) or not all(NAME.fullmatch(n) for n in [OWNER,*USERS])
    or OWNER in USERS or NAS and not re.fullmatch(r"\\\\[a-zA-Z0-9.-]+\\[a-zA-Z0-9_$-]+",NAS)):
    raise ValueError("Invalid studios configuration")
if USERS and not NAS:
    raise ValueError("NAS share required for members")


@dataclass(frozen=True)
class Studio:
    user: str = OWNER
    shared: bool = False
    host: str = LOCAL
    session: str = ""
    provider: str = "workstation"
    readonly: bool = False

    @property
    def origin(self):
        return ("https://" if self.provider=="host" else "http://")+self.host

    @property
    def operator(self):
        return self.provider=="workstation" and self.host==LOCAL


    @property
    def area(self):
        if self.provider=="host":
            return "host:shared" if self.shared else "host:user:"+self.user
        if self.provider=="development":
            return "shared" if self.shared else "user:dev"
        return "shared" if self.shared else "owner" if self.user==OWNER else "user:"+self.user

    @property
    def prefix(self):
        return "/shared" if self.shared else ""

    def stamp(self):
        return dict(studio=self.area, author=self.user)

    def sees(self, job):
        return job.get("studio","owner")==self.area

    def owns(self, job):
        return self.sees(job) and job.get("author",OWNER)==self.user

    def library(self):
        if self.provider!="workstation":
            return {}
        if self.user==OWNER:
            return CONFIGURATION
        return dict(curiosities=CONFIG.get("libraries",{}).get(self.user),
                    curiosities_cli=CONFIGURATION.get("curiosities_cli"))


current = ContextVar("studio",default=Studio())
sessions = {}
attempts = {}
lock = threading.Lock()


def authenticate(name, password):
    # Keep outbound Windows impersonation and any SMB connections in a short-lived process.
    if not NAS or sys.platform!="win32":
        return False
    try:
        return subprocess.run([sys.executable,"-I",str(Path(__file__).with_name("nas_login.py"))],
            input=json.dumps([NAS,name,password]).encode("ascii"),timeout=15,
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW).returncode==0
    except (OSError,subprocess.TimeoutExpired):
        return False


def login(data):
    name=data.get("user","").strip().lower()
    password=data.get("password")
    if name not in USERS and not (name==OWNER and "owner" in CONFIG):
        return None
    if not isinstance(password,str) or not 1<=len(password)<=256 or "\0" in password:
        return None
    now=time.monotonic()
    with lock:
        recent=[t for t in attempts.get(name,[]) if now-t<300]
        if len(recent)>=4:
            return None
        attempts[name]=recent+[now]
    if not authenticate(name,password):
        return None
    token=secrets.token_urlsafe(32)
    with lock:
        attempts.pop(name,None)
        sessions[token]=(name,now+8*3600,secrets.token_hex(16))
    return token


def identify(cookie,shared,logout=False):
    jar=SimpleCookie()
    jar.load(cookie)
    token=jar["sc_member"].value if "sc_member" in jar else ""
    with lock:
        for old in [k for k,v in sessions.items() if v[1]<=time.monotonic()]:
            del sessions[old]
        entry=sessions.pop(token,None) if logout else sessions.get(token)
    return Studio(entry[0],shared,MEMBERS,entry[2]) if entry else None
