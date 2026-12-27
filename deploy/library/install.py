"""Provision a mapped user's home library. Run as root from the deployment directory."""
import json
import os
from pathlib import Path
import pwd
import re
import subprocess
import sys


def require(test):
    if not test:
        raise SystemExit("Check the account binding, private directories and pinned image.")


def private_dir(path,uid,group,mode):
    if not path.exists():
        path.mkdir(mode=mode)
        os.chown(path,uid,group)
        # The issuer socket parent can grant other OS accounts inherited access.
        subprocess.run(["setfacl","-b","-k",str(path)],check=True)
        path.chmod(mode)
    require(path.resolve()==path and path.is_dir())
    st=path.stat()
    require((st.st_uid,st.st_gid,st.st_mode & 0o777)==(uid,group,mode))


user,image=sys.argv[1:]
require(os.getuid()==0 and re.fullmatch(r"sha256:[0-9a-f]{64}",image))
require(re.fullmatch("[a-z0-9][a-z0-9._-]{0,47}",user))
local=Path.cwd()/"local"
accounts=json.loads((local/"config.json").read_bytes())["accounts"]
uid,=[int(k) for k,v in accounts.items() if v==user]
owner=pwd.getpwuid(uid)
home=Path(owner.pw_dir)
require(uid>=1000 and uid!=20191 and home.resolve()==home and home.stat().st_uid==uid)
library=home/"Curiosities"
require("," not in str(library) and "," not in str(local))
if not library.exists():
    subprocess.run(["runuser","-u",owner.pw_name,"--","mkdir","-m700","--",str(library)],check=True)
require(library.resolve()==library and library.is_dir() and library.stat().st_uid==uid
        and library.stat().st_mode & 0o077==0)
sockets=local/"sockets"
require(sockets.resolve()==sockets and sockets.stat().st_uid==20191)
parent=sockets/"libraries"
private_dir(parent,0,20191,0o710)
endpoint=parent/user
private_dir(endpoint,uid,20191,0o750)
subprocess.run(["docker","run","-d","--name","shadow-library-"+user,"--network","none",
    "--restart","unless-stopped","--user",f"{uid}:20191","--cap-drop","ALL",
    "--security-opt","no-new-privileges","--read-only","--pids-limit","64","--memory","512m",
    "--tmpfs","/tmp:size=96m,mode=1777","--mount",f"type=bind,src={library},dst=/library",
    "--mount",f"type=bind,src={endpoint},dst=/bridge",image],check=True)
