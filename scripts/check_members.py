"""Exercise two OS identities in a disposable, offline hosted studio image."""
import argparse
import json
import subprocess
import time

START = """
set -eu
umask 077
mkdir /tmp/data
mkdir -m 750 /tmp/sockets
echo '{"origin":"https://studio.example.test","accounts":{"22001":"first","22002":"second"}}' > /tmp/config.json
exec python scripts/hosted_server.py --config /tmp/config.json --data /tmp/data --sockets /tmp/sockets
"""

# Each client runs inside the disposable container with a different Unix UID.
# Only synthetic user IDs and field references cross the process boundary.
CLIENT = r'''
import http.client, json, re, socket, sys
from urllib.parse import urljoin

class Client(http.client.HTTPConnection):
    def connect(self):
        self.sock=socket.socket(socket.AF_UNIX)
        self.sock.settimeout(15)
        self.sock.connect("/tmp/sockets/studio.sock")

cookie=nonce=""
def call(path,body=None,status=200):
    global cookie
    conn=Client("studio.example.test")
    headers={"Origin":"https://studio.example.test","Content-Type":"application/json",
             "Cookie":cookie,"X-Field":"1","X-Studio":nonce}
    conn.request("GET" if body is None else "POST",path,
                 None if body is None else json.dumps(body),headers)
    response=conn.getresponse()
    content=response.read()
    conn.close()
    assert response.status==status,(path,response.status,status)
    if response.getheader("Set-Cookie"):
        cookie=response.getheader("Set-Cookie").split(";")[0]
    return content

with socket.socket(socket.AF_UNIX) as peer:
    peer.settimeout(5)
    peer.connect("/tmp/sockets/accounts.sock")
    peer.sendall(b"studio")
    code=peer.recv(64).decode()
if sys.argv[1]=="denied":
    assert code=="denied"
    sys.exit(0)
call("/api/login",{"code":code},204)
guide="/diffusion-experiments/field-guide/"
state=json.loads(re.search(rb"window.shadowStudio=(.*?)</script>",call(guide+"studio.html"))[1])
assert state["user"]==sys.argv[1] and state["member"] and not state["readonly"]
nonce=state["session"]
assert "activeAcrossStudios" not in json.loads(call("/api/worker"))
assert json.loads(call("/api/storage"))["fields"]=="Personal studio"
data=json.load(sys.stdin)
if "private" in data:
    for ref in data["private"]:
        call(urljoin(guide,ref),status=404)
    assert data["private"][0] not in call("/api/fields").decode()

def save(image,prefix=""):
    recipe=dict(file=image["file"],hash=image["hash"],action="save",
                settings=dict(plate=dict(family="orbit"),palette="Orchid"))
    return json.loads(call(prefix+"/api/print",recipe))["id"]

if "verify" in data:
    entries=json.loads(call("/shared/api/fields"))
    assert len(entries)==3
    assert {x["author"] for x in entries if x["mode"]=="print"}=={"first","second"}
    assert all(x["mine"]==(x["author"]==state["user"]) for x in entries)
else:
    assert json.loads(call("/api/fields"))==[]
    item=json.loads(call(guide+"catalog.js").split(b"=",1)[1])["seedplates"][0]
    own=save(item)
    row,=json.loads(call("/api/fields"))
    assert row["mine"] and row["id"]==own and row["studio"]=="host:user:"+state["user"]
    image=row["images"][0]
    if state["user"]=="first":
        call("/api/share",dict(file=image["file"],hash=image["hash"]))
    shared=json.loads(call("/shared/api/fields"))
    snapshot=next(x for x in shared if x["mode"]=="snapshot")
    assert snapshot["studio"]=="host:shared" and snapshot["author"]=="first"
    branch=save(snapshot["images"][0],"/shared")
    rows=json.loads(call("/shared/api/fields"))
    assert any(x["id"]==branch and x["parentRun"]==snapshot["id"] and x["mine"] for x in rows)
    print(json.dumps({"private":[image[k] for k in ("file","thumb","meta")]}))
call("/api/logout",{},204)
'''


def verify(image):
    container = subprocess.check_output([
        "docker", "run", "--rm", "-d", "--network", "none", "--read-only",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--user", "20191:20191", "--tmpfs", "/tmp:mode=1777,size=96m",
        "--entrypoint", "sh", image, "-c", START], text=True).strip()
    try:
        def member(uid, name, **data):
            return subprocess.check_output([
                "docker", "exec", "-i", "--user", f"{uid}:20191", container,
                "python", "-c", CLIENT, name], input=json.dumps(data), text=True, timeout=120)
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            if subprocess.run(["docker", "exec", container, "test", "-S",
                               "/tmp/sockets/studio.sock"]).returncode == 0:
                break
            time.sleep(2)
        else:
            subprocess.run(["docker", "logs", "--tail", "15", container])
            raise RuntimeError("Test studio did not start in two minutes")
        member(22003, "denied")
        first = json.loads(member(22001, "first"))
        second = json.loads(member(22002, "second", **first))
        member(22001, "first", verify=True, **second)
        member(22002, "second", verify=True, **first)
        print("Two member accounts, reciprocal privacy, shared branches and unlisted UID denial passed.")
    finally:
        subprocess.run(["docker", "stop", "-t", "5", container], check=True, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", help="Locally built Shadow Cauldron image")
    verify(parser.parse_args().image)
