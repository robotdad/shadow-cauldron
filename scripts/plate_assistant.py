"""Owner-only local Geometry conversations. No authority to submit jobs."""
from collections import deque
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Lock
from time import monotonic

from plate_proposals import validate

MODELS = ("gpt-6.1-terra", "gpt-6.2-sol")
TTL = 1800
MAX_TURNS = 8
HISTORY = {}
LOCK = Lock()
RECENT = deque()
ACTIVE = Lock()


def model_for(sc):
    model = os.environ.get("SHADOW_ASSISTANT_MODEL", MODELS[0])
    if (sc.operator or sc.provider == "development") and not sc.shared and not sc.readonly:
        if os.getenv("SHADOW_ASSISTANT_PYTHON") and model in MODELS:
            return model
    return None


def invoke(data, model):
    # Pass just the provider credential plus essentials for Python and the SDK.
    keys = ("SYSTEMROOT", "WINDIR", "COMSPEC", "PATH", "PATHEXT", "LANG", "LC_ALL",
            "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE")
    env = {k: os.environ[k] for k in keys if k in os.environ}
    for key in ("COPILOT_AGENT_TOKEN", "COPILOT_GITHUB_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"):
        if os.environ.get(key):
            env[key] = os.environ[key]
            break
    else:
        return {"error": "credential_missing"}
    command = [os.environ["SHADOW_ASSISTANT_PYTHON"], "-I", "-B",
               str(Path(__file__).with_name("plate_agent.py").resolve())]
    with TemporaryDirectory(prefix="cauldron-turn-", ignore_cleanup_errors=True) as home:
        return exchange(socket.socketpair(), home, command, env, data, model)


def exchange(pair, home, command, env, data, model):
    client, child = pair
    with client, child:
        env.update(HOME=home, USERPROFILE=home, LOCALAPPDATA=home, APPDATA=home,
                   TMP=home, TEMP=home, TMPDIR=home, CUDA_VISIBLE_DEVICES="-1")
        options = {}
        if sys.platform == "win32":
            options["creationflags"] = subprocess.CREATE_NO_WINDOW
        else:
            options["pass_fds"] = (child.fileno(),)
            command.append(str(child.fileno()))
        with subprocess.Popen(command, env=env, cwd=home, stdin=subprocess.PIPE,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **options) as proc:
            try:
                if sys.platform == "win32":
                    proc.stdin.write(child.share(proc.pid).hex().encode() + b"\n")
                proc.stdin.close()
                child.close()
                client.settimeout(100)
                payload = json.dumps(dict(data=data, model=model), ensure_ascii=False).encode()
                if len(payload) >= 31999:
                    raise ValueError("Conversation is too long. Clear it and try a shorter brief.")
                client.sendall(payload + b"\n")
                with client.makefile("rb") as response:
                    line = response.readline(12000)
                proc.wait(timeout=5)
                return json.loads(line)
            finally:
                if proc.poll() is None:
                    proc.kill()


def handle(sc, body):
    model = model_for(sc)
    if not model:
        return 403, {"error": "Assistant unavailable for this studio."}
    if (type(body) is not dict or type(body.get("chat")) is not str
            or not re.fullmatch("[0-9a-f]{32}", body["chat"])):
        raise ValueError("Invalid conversation.")
    key = (sc.user, sc.area, sc.session, sc.provider, body["chat"])
    action = body.get("action")
    now = monotonic()
    with LOCK:
        for old in list(HISTORY):
            if now - HISTORY[old]["time"] > TTL:
                HISTORY.pop(old)
        chat = HISTORY.get(key)
        if action == "clear":
            HISTORY.pop(key, None)
            return 200, {"turns": []}
        if action == "history":
            return 200, {"turns": chat["turns"] if chat else []}
        if action != "ask" or set(body) != {"action", "chat", "plate", "prompt", "version"}:
            raise ValueError("Unknown assistant action.")
        prompt = body["prompt"]
        if type(prompt) is not str or not prompt.strip() or len(prompt) > 2400:
            raise ValueError("Use a brief of up to 2,400 characters.")
        plate = validate(body["plate"])
        turns = chat["turns"] if chat else []
        if type(body["version"]) is not int or body["version"] != len(turns):
            return 409, {"error": "Conversation changed or expired. Reopen the assistant."}
        while RECENT and RECENT[0] < now - 3600:
            RECENT.popleft()
        if len(turns) >= MAX_TURNS or len(RECENT) >= 40:
            return 429, {"error": "Clear this conversation after eight turns." if len(turns) >= MAX_TURNS
                         else "Assistant hourly limit reached."}
        if not ACTIVE.acquire(False):
            return 409, {"error": "Another request is in progress. Try again shortly."}
        RECENT.append(now)
        if chat is None:
            chat = HISTORY[key] = dict(time=now, turns=turns)
        previous = next((t["plates"] for t in reversed(turns) if t["plates"]), [])
        context = [{"artist": t["prompt"][:450], "assistant": t["reply"][:350]} for t in turns[-3:]]
    try:
        data = dict(plate=plate, previous=previous, context=context, request=prompt.strip())
        result = invoke(data, model)
        if not isinstance(result, dict) or "error" in result:
            return 503, {"error": "Copilot is unavailable. Check provider access or try again later."}
        if type(result["reply"]) is not str or not 0 < len(result["reply"].strip()) <= 1400:
            raise ValueError("Invalid reply.")
        options = result["plates"]
        if not isinstance(options, list) or len(options) > 4:
            raise ValueError("Invalid proposal count.")
        turn = dict(prompt=prompt, reply=result["reply"], plate=plate,
                    plates=[validate(p) for p in options], model=model)
        if options and result.get("interrupted"):
            turn["interrupted"] = True
        with LOCK:
            if HISTORY.get(key) is not chat:
                return 409, {"error": "Conversation ended."}
            turns.append(turn)
            chat["time"] = monotonic()
            return 200, {"turns": list(turns)}
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return 503, {"error": "No verified assistant response. Your plate is unchanged."}
    finally:
        ACTIVE.release()
