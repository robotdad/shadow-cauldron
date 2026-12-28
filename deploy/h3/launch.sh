#!/usr/bin/env bash
# CWD is a private, single-use attempt directory. No port or persistent Comfy process.
set -euo pipefail
umask 077
job=$PWD
code=$(cd "$(dirname "$0")" && pwd)
gate="$code/../../scripts/gpu_lock.py"
if [[ "$1" == once ]]; then
    exec 9<"$HOME/.cache/comfyui-worker/gpu.lock"
    exec /usr/bin/python3 "$gate" attempt /bin/bash "$code/launch.sh" locked
fi
source "${SHADOW_H3_HOME:?}/config.sh"
cd "$job"
export COMFY_JOB_MEMORY_GIB=76
test -f "$release/comfy_extras/nodes_minimax_h3.py"
test -d "$D/custom_nodes/h3_experiments"
test -x "$py"
command -v ffmpeg >/dev/null
command -v ffprobe >/dev/null
prepare() {
    test -f motion.json
    mkdir output temp user
    ln -s "$D/models" models
    ln -s "$D/custom_nodes" custom_nodes
}
if [[ "$1" == check ]]; then
    prepare
    exec env CUDA_VISIBLE_DEVICES="" timeout 90 "$py" -B "$code/render.py" check "$release"
fi
[[ "$1" == probe || "$1" == locked ]]
if [[ "$1" == probe ]]; then
    /usr/bin/python3 "$gate" probe
else
    /usr/bin/python3 "$gate" verify
    prepare
fi
function idle_status {
    local states
    states=$(systemctl --user show shadow-comfy.service comfyui-worker.service shadow-ltx.service --property=ActiveState --value) || return 1
    [[ -n "$states" ]] && ! grep -qvE '^(inactive|failed|)$' <<<"$states" || return 1
    states=$(systemctl show spark-vllm-standalone.service spark-ray-worker.service spark-ray-head.service spark-proxy.service spark-ray-vllm.service spark-swarm-stack.service --property=ActiveState --value) || return 1
    [[ -n "$states" ]] && ! grep -qvE '^(inactive|failed|)$' <<<"$states" || return 1
    test -z "$(ss -H -ltn 'sport = :8001')" || return 1
    /usr/bin/python3 - <<'PY'
import json,urllib.request,shutil,subprocess
from pathlib import Path
state=subprocess.check_output(["systemctl","--user","show","prose-detector.service","--property=ActiveState","--value"],text=True,timeout=4).strip()
if state=="active":
    with urllib.request.urlopen("http://127.0.0.1:8087/ready",timeout=1.5) as r:s=json.load(r)
    if s.get("status")!="idle" or s.get("inkling_running") is not False or not s.get("model_load_verified"):raise SystemExit(1)
elif state!="inactive":raise SystemExit(1)
if shutil.disk_usage(".").free < 200*(1024**3):raise SystemExit(1)
PY
}
idle_status || exit 75
/usr/bin/python3 "$root/comfy-worker-admission.py" --preflight-only
if [[ "$1" == probe ]]; then exit 0; fi
test ! -f cancel
/usr/bin/python3 "$root/comfy-worker-admission.py" "$py" -B "$code/render.py" render "$release" >render.log 2>&1 &
own=$!
function stop_ours {
    if kill -0 "$own" 2>/dev/null; then kill -TERM "$own"; wait "$own" || true; fi
}
trap stop_ours EXIT
trap 'exit 130' INT TERM HUP
while kill -0 "$own" 2>/dev/null; do
    if [[ -f cancel ]] || (( SECONDS>900 )) || ! idle_status; then echo 'Yielding to protected work or timeout'; exit 75; fi
    sleep 2
done
wait "$own"
trap - EXIT INT TERM HUP
exec 9<&-
test ! -f cancel
exec timeout 150 "$py" -B "$code/render.py" encode
