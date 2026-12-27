"""Personal Shadow Cauldron client. Pair from the hosted Studios menu."""
import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import sys
from urllib.parse import urlencode, urljoin, urlsplit

PROFILE = Path.home() / ".shadow-cauldron-agent"
PAGE = "/diffusion-experiments/field-guide/field.html"


def protect(data, decrypt=False):
    """Use current-user DPAPI on Windows. POSIX profiles are mode 0600."""
    if os.name != "nt":
        return data
    import ctypes as c
    from ctypes.wintypes import DWORD

    class Blob(c.Structure):
        _fields_ = [("size", DWORD), ("data", c.c_void_p)]

    buf = c.create_string_buffer(data)
    src, dst = Blob(len(data), c.addressof(buf)), Blob()
    api = c.windll.crypt32
    fn = api.CryptUnprotectData if decrypt else api.CryptProtectData
    if not fn(c.byref(src), None, None, None, None, 1, c.byref(dst)):
        raise c.WinError()
    try:
        return c.string_at(dst.data, dst.size)
    finally:
        c.windll.kernel32.LocalFree(c.c_void_p(dst.data))


def validate(origin, user):
    if not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::[0-9]+)?", origin) or urlsplit(origin).port == 0:
        raise ValueError("Supply the exact HTTPS origin without a path.")
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,47}", user):
        raise ValueError("Use the account shown in Studios.")


def pair(origin, user):
    validate(origin, user)
    token = f"sc1.{user}.{secrets.token_hex(32)}"
    data = protect(json.dumps([origin, user, token]).encode())
    tmp = PROFILE.with_suffix(".tmp-" + secrets.token_hex(8))
    with open(tmp, "xb", opener=lambda p, flags: os.open(p, flags, 0o600)) as f:
        f.write(data)
    tmp.replace(PROFILE)
    code = hashlib.sha256(token.encode()).hexdigest()[:32]
    return dict(studio=origin, user=user, pairingCode=code)


class Client:
    def __init__(self):
        if os.name != "nt" and PROFILE.stat().st_mode & 0o077:
            raise ValueError("The agent profile must be private (0600).")
        self.origin, self.user, self.token = json.loads(protect(PROFILE.read_bytes(), True))
        validate(self.origin, self.user)
        if not re.fullmatch(r"sc1\." + re.escape(self.user) + r"\.[a-f0-9]{64}", self.token):
            raise ValueError("Invalid profile. Pair again.")
        self.page = self.origin + PAGE

    def request(self, path, body=None, binary=False):
        # Never send a credential to a link supplied by a recipe or follow a redirect.
        conn = http.client.HTTPSConnection(urlsplit(self.origin).netloc, timeout=30)
        headers = {"Authorization":"Bearer " + self.token, "X-Field":"1",
                   "Content-Type":"application/json"}
        try:
            conn.request("GET" if body is None else "POST", path,
                         None if body is None else json.dumps(body), headers)
            response = conn.getresponse()
            if response.status != 200:
                message = "Check the studio version and pairing."
                if response.getheader("Content-Type","").startswith("application/json"):
                    message = json.load(response).get("error", message)
                raise ValueError(f"HTTP {response.status}: {message}")
            return response.read() if binary else json.load(response)
        finally:
            conn.close()

    def execute(self, action, ref=None, recipe=None, output=None):
        if action in ("whoami","worker","ideas"):
            return self.request("/api/agent" if action=="whoami" else "/api/"+action)
        if action in ("fields","status"):
            jobs = self.request("/api/fields")
            rows = []
            for job in jobs:
                if action=="status" and job["id"]!=ref:
                    continue
                url = self.page+"?"+urlencode({"run":job["id"]})
                rows.append(dict(id=job["id"], status=job["status"], mode=job["mode"],
                                 completed=len(job["images"]), url=url))
            if action=="fields":
                return rows
            if not rows:
                raise ValueError("Unknown personal field.")
            return rows[0]
        body = dict(recipe or {})
        if ref=="prompt":
            body["mode"]="prompt"
        elif ref=="motion" and body.get("mode")=="motion":
            pass  # Ordered keyframes or a comparison run are in the recipe.
        elif ref and ref.startswith(self.origin + "/diffusion-experiments/field-guide/"):
            body["url"]=ref
        else:
            raise ValueError("Expected a personal link from the paired studio.")
        if action=="image":
            image = self.request("/api/resolve",body).get("image")
            if not image:
                raise ValueError("Choose one image.")
            url = urljoin(self.page,image["file"])
            if not url.startswith(self.origin + "/diffusion-experiments/runs/fields/"):
                raise ValueError("Unexpected media URL.")
            data = self.request(urlsplit(url).path,binary=True)
            if hashlib.sha256(data).hexdigest()!=image["hash"]:
                raise ValueError("Image no longer matches its receipt.")
            with output.open("xb") as f:
                f.write(data)
            return dict(file=str(output),hash=image["hash"])
        result = self.request("/api/"+action,body)
        if action=="resolve":
            for image in result.get("images",[]):
                image["url"]=self.page+"?"+urlencode({"run":result["run"],"image":image["file"]})
        if action=="start" and "id" in result:
            result.setdefault("url",self.page+"?"+urlencode({"run":result["id"]}))
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action",required=True)
    setup = commands.add_parser("pair",help="Replace the local agent key and print its public pairing code")
    setup.add_argument("origin")
    setup.add_argument("user")
    for action in ("whoami","worker","ideas","fields","status","resolve","image","plan","draft","start"):
        sub = commands.add_parser(action)
        if action not in ("whoami","worker","ideas","fields"):
            sub.add_argument("reference",help="Personal URL, field ID for status, prompt or motion")
        if action in ("plan","draft","start"):
            sub.add_argument("--recipe",type=Path)
        if action=="image":
            sub.add_argument("output",type=Path)
    args = parser.parse_args()
    if args.action=="pair":
        result = pair(args.origin,args.user)
    else:
        recipe = json.loads(args.recipe.read_text(encoding="utf-8-sig")) if getattr(args,"recipe",None) else None
        result = Client().execute(args.action,getattr(args,"reference",None),recipe,getattr(args,"output",None))
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    try:
        main()
    except (OSError,ValueError,TypeError,http.client.HTTPException) as exc:
        sys.exit(str(exc))
