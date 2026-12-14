#!/usr/bin/env bash
# Dedicated loopback instance using the same admission lock and supervisor as the host.
set -euo pipefail
root="$HOME/.local/share/shadow-cauldron"
mkdir -p "$HOME/.cache/comfyui-worker"
exec 9>"$HOME/.cache/comfyui-worker/gpu.lock"
flock -n 9 || exit 1
guard="$root/comfy-worker-guard.py"
if [[ -n "${SHADOW_PEER_PROFILE:-}" ]]; then
    guard="$root/app/scripts/worker_admission.py"
else
    apps=$(timeout 5 nvidia-smi --query-compute-apps=pid --format=csv,noheader)
    [[ -z "$apps" ]] || exit 1
    available=$(awk '/MemAvailable:/ {print $2}' /proc/meminfo)
    (( available >= 96 * 1024 * 1024 )) || exit 1
fi
export HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 PYTHONUNBUFFERED=1
export SHADOW_STUDIO="$root/app"
cd "$root/runtime"
exec /usr/bin/python3 "$guard" "$root/venv/bin/python" main.py \
    --listen 127.0.0.1 --port 8192 --base-directory "$root/comfy" \
    --reserve-vram 32 --cache-none --disable-auto-launch --offline \
    --disable-all-custom-nodes --whitelist-custom-nodes diffusion_lab
