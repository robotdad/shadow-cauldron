"""Build a signed, source-only Linux studio bundle from a clean Git commit."""
import argparse
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode("utf8")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("version")
    cli.add_argument("--key", type=Path, required=True)
    args = cli.parse_args()
    if not re.fullmatch(r"v\d+\.\d+\.\d+(-preview\.\d+)?", args.version):
        cli.error("Use vX.Y.Z or vX.Y.Z-preview.N")
    if git("status", "--porcelain"):
        cli.error("Commit or set aside pending changes first")
    commit = git("rev-parse", "HEAD").strip()
    allow = git("show", commit + ":deploy/Dockerfile.dockerignore")
    files = {line[1:]: git("show", commit + ":" + line[1:])
             for line in allow.splitlines() if line.startswith("!")}
    bundle = {"version":args.version, "commit":commit, "schema":1, "files":files}
    out = ROOT / "dist" / args.version / "studio.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("xb") as stream:
        stream.write(json.dumps(bundle, sort_keys=True, ensure_ascii=False).encode())
    subprocess.run(["ssh-keygen", "-Y", "sign", "-n", "shadow-cauldron",
                    "-f", str(args.key), str(out)], check=True)
    print(commit, out)


if __name__ == "__main__":
    main()
