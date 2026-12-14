"""Local CLI for an agent or person using the field API. No third-party packages."""
import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ORIGIN = "http://127.0.0.1:8191"
PAGE = ORIGIN + "/diffusion-experiments/field-guide/field.html"


SCOPE = ""


def call(action, payload=None):
    headers = {"Origin": ORIGIN, "X-Field": "1", "Content-Type": "application/json"}
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(ORIGIN+SCOPE+"/api/"+action, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as result:
        return json.load(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["resolve","plan","draft","start","status","stop"])
    parser.add_argument("reference", help="Local image, field or draft URL. Use a field ID for status or stop, or prompt for a new text field.")
    parser.add_argument("--recipe",type=Path,help="JSON options for plan, draft or start")
    global SCOPE, PAGE
    parser.add_argument("--shared",action="store_true",help="Use the shared studio for an ID or prompt")
    args = parser.parse_args()
    if args.reference.startswith("http://localhost:8192/shared/"):
        args.reference=ORIGIN+args.reference[len("http://localhost:8192"):]
    if args.shared or args.reference.startswith(ORIGIN+"/shared/"):
        SCOPE="/shared"
        PAGE=ORIGIN+SCOPE+PAGE[len(ORIGIN):]
    if args.action == "status":
        result=next((j for j in call("fields") if j["id"]==args.reference),None)
        if not result:
            raise ValueError("Unknown field ID")
        result["completed"]=len(result.pop("images"))
        result["url"]=PAGE+"?run="+args.reference
    elif args.action=="stop":
        result=call("stop",{"id":args.reference})
    else:
        body=json.loads(args.recipe.read_text(encoding="utf-8-sig")) if args.recipe else {}
        result=call(args.action,dict(body,mode="prompt") if args.reference=="prompt" else dict(body,url=args.reference))
        if args.action=="start":
            result["url"]=PAGE+"?run="+result["id"]
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    try:
        main()
    except urllib.error.HTTPError as exc:
        sys.exit(exc.read().decode(errors="replace")[:500])
    except (OSError,ValueError,TypeError) as exc:
        sys.exit(str(exc))

