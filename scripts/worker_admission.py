#!/usr/bin/env python3
"""Fail-closed admission and runtime supervisor for Shadow Cauldron ComfyUI.

The launcher and heartbeat use the same available-memory and pressure checks.
GPU processes must belong to this worker or to a verified peer. An inactive
peer permits solo operation. The supervisor terminates only its own child.
"""
import argparse
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
from urllib.request import urlopen

GIB = 1024 ** 3

DEFAULT_LIMITS = {
    "safety_reserve_start_gib": 16.0,
    "safety_reserve_running_gib": 10.0,
    "max_psi_some_start": 10.0,
    "max_psi_full_start": 5.0,
    "max_psi_full_running": 25.0,
}


def output(*args):
    return subprocess.check_output(args, text=True, timeout=4).strip()


def group(pid):
    row = Path(f"/proc/{pid}/cgroup").read_text().strip()
    if not row.startswith("0::/") or "\n" in row:
        raise ValueError("Expected unified cgroups v2")
    return row[3:]


def parse_meminfo_available(text):
    for line in text.splitlines():
        if line.startswith("MemAvailable:"):
            parts = line.split()
            if len(parts) < 2:
                raise ValueError("Malformed MemAvailable line")
            return int(parts[1]) * 1024
    raise RuntimeError("MemAvailable unavailable")


def available_memory():
    return parse_meminfo_available(Path("/proc/meminfo").read_text())


def parse_memory_psi(text):
    some_avg10 = None
    full_avg10 = None
    for line in text.splitlines():
        parts = line.strip().split()
        if not parts:
            continue
        kind = parts[0]
        kv = dict(tok.split("=", 1) for tok in parts[1:] if "=" in tok)
        if kind == "some" and "avg10" in kv:
            some_avg10 = float(kv["avg10"])
        elif kind == "full" and "avg10" in kv:
            full_avg10 = float(kv["avg10"])
    if some_avg10 is None or full_avg10 is None:
        raise RuntimeError("Memory PSI avg10 unavailable")
    return some_avg10, full_avg10


def memory_psi():
    return parse_memory_psi(Path("/proc/pressure/memory").read_text())


def gpu_processes():
    raw = output(
        "nvidia-smi",
        "--query-compute-apps=pid,used_memory",
        "--format=csv,noheader,nounits",
    )
    procs = []
    for row in raw.splitlines():
        row = row.strip()
        if not row:
            continue
        pid_s, mib_s = [part.strip() for part in row.split(",", 1)]
        pid = int(pid_s)
        mib = 0 if mib_s.upper() in ("[N/A]", "N/A") else int(mib_s)
        procs.append((pid, group(pid), mib))
    return procs


def resolve_limits(config):
    cfg = config or {}
    return {
        "safety_reserve_start_gib": float(
            cfg.get("safety_reserve_start_gib", DEFAULT_LIMITS["safety_reserve_start_gib"])
        ),
        "safety_reserve_running_gib": float(
            cfg.get("safety_reserve_running_gib", DEFAULT_LIMITS["safety_reserve_running_gib"])
        ),
        "max_psi_some_start": float(
            cfg.get("max_psi_some_start", DEFAULT_LIMITS["max_psi_some_start"])
        ),
        "max_psi_full_start": float(
            cfg.get("max_psi_full_start", DEFAULT_LIMITS["max_psi_full_start"])
        ),
        "max_psi_full_running": float(
            cfg.get("max_psi_full_running", DEFAULT_LIMITS["max_psi_full_running"])
        ),
    }


def extract_peer_config(config):
    if not config:
        return None
    if "peer" in config:
        peer = config["peer"]
        return peer if isinstance(peer, dict) and peer.get("unit") else None
    if config.get("unit"):
        return {
            "unit": config["unit"],
            "port": config["port"],
            "model": config.get("model"),
            "allowed_models": config.get("allowed_models"),
        }
    return None


def permitted(
    available,
    psi_some_avg10,
    psi_full_avg10,
    peer_cgroup,
    peer_verified,
    own_cgroup,
    processes,
    starting,
    limits=None,
    job_memory_gib=0.0,
    peer_active_busy_reason=None,
):
    lim = resolve_limits(limits)
    if available < 0 or psi_some_avg10 < 0 or psi_full_avg10 < 0 or job_memory_gib < 0:
        return False, "Invalid negative telemetry or job memory value"

    if peer_active_busy_reason:
        return False, peer_active_busy_reason

    peer_seen = False
    for path, mib in processes:
        if path == own_cgroup:
            if starting:
                return False, f"Own GPU compute already active during start preflight ({mib} MiB)"
        elif peer_verified and peer_cgroup and path == peer_cgroup:
            peer_seen = True
        else:
            return False, f"Unrecognized or unverified GPU compute cgroup: {path} ({mib} MiB)"

    avail_gib = available / GIB
    if starting:
        req_gib = lim["safety_reserve_start_gib"] + float(job_memory_gib)
        if avail_gib < req_gib:
            return (
                False,
                f"MemAvailable {avail_gib:.2f} GiB below start requirement {req_gib:.2f} GiB "
                f"(host reserve {lim['safety_reserve_start_gib']:.1f} GiB + job {float(job_memory_gib):.1f} GiB)",
            )
        if psi_some_avg10 >= lim["max_psi_some_start"] or psi_full_avg10 >= lim["max_psi_full_start"]:
            return (
                False,
                f"Host memory pressure too high at start "
                f"(PSI some.avg10={psi_some_avg10:.2f}% limit {lim['max_psi_some_start']:.1f}%, "
                f"full.avg10={psi_full_avg10:.2f}% limit {lim['max_psi_full_start']:.1f}%)",
            )
    else:
        floor_gib = lim["safety_reserve_running_gib"]
        if avail_gib < floor_gib:
            return (
                False,
                f"MemAvailable {avail_gib:.2f} GiB below host OOM safety floor {floor_gib:.1f} GiB",
            )
        if psi_full_avg10 >= lim["max_psi_full_running"]:
            return (
                False,
                f"Host memory stall too high while running "
                f"(PSI full.avg10={psi_full_avg10:.2f}% >= {lim['max_psi_full_running']:.1f}%)",
            )

    mode = "co-resident" if peer_seen else "solo"
    return (
        True,
        f"ok ({mode}; MemAvailable={avail_gib:.2f} GiB, "
        f"PSI some={psi_some_avg10:.2f}% full={psi_full_avg10:.2f}%)",
    )


def inspect_peer(peer_cfg, own_cgroup, starting):
    if not peer_cfg:
        return "none", None, "No co-resident peer configured"

    unit = peer_cfg.get("unit", "")
    if not re.fullmatch(r"[a-z0-9-]+\.service", unit) or unit in (
        "shadow-comfy.service",
        "comfyui-worker.service",
    ):
        return "refuse", None, f"Invalid peer unit name: {unit!r}"

    uid = os.getuid()
    expected_cgroup = f"/user.slice/user-{uid}.slice/user@{uid}.service/app.slice/{unit}"
    if expected_cgroup == own_cgroup:
        return "refuse", None, "Peer cgroup matches own cgroup"

    raw = output(
        "systemctl", "--user", "show", unit,
        "-p", "ControlGroup", "-p", "ActiveState", "-p", "MainPID",
    )
    identity = dict(line.split("=", 1) for line in raw.splitlines() if "=" in line)
    active_state = identity.get("ActiveState", "")
    if active_state in ("inactive", "failed"):
        return "none", expected_cgroup, f"Peer unit {unit} is {active_state} (solo mode)"
    if active_state != "active":
        return "refuse", expected_cgroup, f"Peer unit {unit} is transitioning ({active_state})"

    main_pid = int(identity.get("MainPID", "0"))
    if main_pid <= 0 or identity.get("ControlGroup") != expected_cgroup:
        return "refuse", expected_cgroup, f"Peer unit {unit} cgroup/MainPID mismatch"
    if group(main_pid) != expected_cgroup:
        return "refuse", expected_cgroup, f"Peer MainPID {main_pid} cgroup mismatch"

    port = int(peer_cfg["port"])
    with urlopen(f"http://127.0.0.1:{port}/ready", timeout=1.5) as response:
        state = json.load(response)

    if not state.get("model_load_verified"):
        return "refuse", expected_cgroup, f"Peer {unit} /ready model not verified: {state}"

    allowed_models = peer_cfg.get("allowed_models")
    single_model = peer_cfg.get("model")
    if allowed_models:
        if state.get("loaded_model_id") not in allowed_models:
            return (
                "refuse",
                expected_cgroup,
                f"Peer {unit} loaded_model_id {state.get('loaded_model_id')!r} not in allowed_models",
            )
    elif single_model:
        if state.get("loaded_model_id") != single_model:
            return (
                "refuse",
                expected_cgroup,
                f"Peer {unit} loaded_model_id {state.get('loaded_model_id')!r} != {single_model!r}",
            )

    allowed_statuses = ("idle",) if starting else ("idle", "busy")
    peer_status = state.get("status")
    if peer_status not in allowed_statuses:
        return (
            "refuse",
            expected_cgroup,
            f"Peer {unit} is busy/unavailable (status={peer_status!r}, allowed={allowed_statuses})",
        )

    return "verified", expected_cgroup, "verified"


def observe(config, starting, job_memory_gib=0.0):
    cfg = config or {}
    if cfg.get("host") and os.uname().nodename != cfg["host"]:
        return False, f"Host mismatch: expected {cfg['host']}, got {os.uname().nodename}"

    limits = resolve_limits(cfg)
    own_cgroup = group(os.getpid())
    available = available_memory()
    psi_some, psi_full = memory_psi()
    procs_full = gpu_processes()
    procs = [(cg, mib) for _, cg, mib in procs_full]

    has_non_own = any(cg != own_cgroup for cg, _ in procs)
    peer_cfg = extract_peer_config(cfg)
    peer_verified = False
    peer_cgroup = None
    peer_busy_reason = None

    if peer_cfg is not None:
        state_kind, peer_cgroup, peer_reason = inspect_peer(peer_cfg, own_cgroup, starting)
        if state_kind == "verified":
            peer_verified = True
        elif state_kind == "refuse":
            if has_non_own or starting:
                peer_busy_reason = f"Peer verification refused: {peer_reason}"
        elif state_kind == "none" and has_non_own:
            return False, f"Foreign GPU compute present while peer inactive: {peer_reason}"

    return permitted(
        available=available,
        psi_some_avg10=psi_some,
        psi_full_avg10=psi_full,
        peer_cgroup=peer_cgroup,
        peer_verified=peer_verified,
        own_cgroup=own_cgroup,
        processes=procs,
        starting=starting,
        limits=limits,
        job_memory_gib=job_memory_gib,
        peer_active_busy_reason=peer_busy_reason,
    )


def _env_job_memory_gib():
    raw = os.environ.get("SHADOW_JOB_MEMORY_GIB", "").strip()
    if not raw:
        return 0.0
    return float(raw)


def load_config():
    profile_path = os.environ.get("SHADOW_PEER_PROFILE", "").strip()
    if profile_path:
        p = Path(profile_path)
        if not p.exists():
            raise FileNotFoundError(f"Configured SHADOW_PEER_PROFILE not found: {profile_path}")
        return json.loads(p.read_text())
    default_profile = Path.home() / ".local/share/shadow-cauldron/peer.json"
    if default_profile.is_file():
        return json.loads(default_profile.read_text())
    return {}


def evaluate(starting=True, job_memory_gib=None):
    try:
        config = load_config()
        job_gib = _env_job_memory_gib() if job_memory_gib is None else float(job_memory_gib)
        return observe(config, starting, job_memory_gib=job_gib)
    except Exception as exc:
        return False, f"Admission telemetry/config failure: {type(exc).__name__}: {exc}"


def admit(starting=True, job_memory_gib=None):
    """Boolean compatibility wrapper for Shadow Cauldron remote_worker.py."""
    ok, _reason = evaluate(starting=starting, job_memory_gib=job_memory_gib)
    return ok


def supervise(command, job_memory_gib=None):
    ok, reason = evaluate(starting=True, job_memory_gib=job_memory_gib)
    if not ok:
        print(f"Shadow ComfyUI admission refused: {reason}", file=sys.stderr, flush=True)
        return 1

    child = subprocess.Popen(command)
    closing = False

    def stop(*_):
        nonlocal closing
        closing = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    stop_reason = None
    try:
        while child.poll() is None and not closing:
            ok, reason = evaluate(starting=False)
            if not ok:
                stop_reason = f"Guard stopped Shadow ComfyUI (preserving peer/other workloads): {reason}"
                break
            time.sleep(1)
    except Exception as exc:
        if not closing:
            stop_reason = f"Guard loop failed closed: {type(exc).__name__}: {exc}"
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)
    if stop_reason:
        print(stop_reason, file=sys.stderr, flush=True)
        return 2
    return 0 if closing else child.returncode


def main(argv):
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("--job-memory-gib", type=float, default=None)
    args, rest = parser.parse_known_args(argv)
    if args.preflight_only:
        ok, reason = evaluate(starting=True, job_memory_gib=args.job_memory_gib)
        print(json.dumps({"admitted": ok, "reason": reason}))
        return 0 if ok else 1
    if not rest:
        print(
            "Usage: worker_admission.py [--preflight-only] [--job-memory-gib N] [<command> ...]",
            file=sys.stderr,
        )
        return 2
    return supervise(rest, job_memory_gib=args.job_memory_gib)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
