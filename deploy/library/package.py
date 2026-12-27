"""Bundle only the pinned Curiosities source and production dependency hashes."""
from pathlib import Path
import hashlib
import subprocess
import sys
import tarfile
import tempfile

HERE=Path(__file__).resolve().parent
PIN="e8262fdb6fb8dffc9537e6cf64bc32ee03fa2a55"
repo=Path(sys.argv[1]).resolve()
assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=repo,text=True).strip()==PIN
assert not subprocess.check_output(["git","status","--porcelain"],cwd=repo)
out=Path(sys.argv[2]).resolve()
with tempfile.TemporaryDirectory() as tmp:
    req=Path(tmp)/"requirements.txt"
    subprocess.run(["uv","export","--no-dev","--no-emit-project","--frozen","--offline","--quiet",
                    "--format","requirements-txt","--output-file",str(req)],cwd=repo,check=True)
    with tarfile.open(out,"w:gz") as archive:
        archive.add(req,"requirements.txt")
        for f in ("Dockerfile","bridge.py","check.py"):
            archive.add(HERE/f,f)
        for rel in subprocess.check_output(["git","ls-files","src/curiosities"],cwd=repo,text=True).splitlines():
            archive.add(repo/rel,rel)
print(hashlib.sha256(out.read_bytes()).hexdigest())
