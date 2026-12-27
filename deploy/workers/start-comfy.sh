#!/usr/bin/env bash
# Dedicated loopback instance using the unified Spark admission lock and supervisor.
set -euo pipefail
root="$HOME/.local/share/shadow-cauldron"
mkdir -p "$HOME/.cache/comfyui-worker"
exec 9>"$HOME/.cache/comfyui-worker/gpu.lock"
flock -n 9 || { echo 'Managed GPU worker lock already held' >&2; exit 1; }
guard="$root/app/scripts/worker_admission.py"
export HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 PYTHONUNBUFFERED=1
export SHADOW_STUDIO="$root/app"
cd "$root/runtime"
exec /usr/bin/python3 "$guard" "$root/venv/bin/python" main.py \
    --listen 127.0.0.1 --port 8192 --base-directory "$root/comfy" \
    --reserve-vram 12 --cache-none --disable-auto-launch --offline \
    --disable-all-custom-nodes --whitelist-custom-nodes diffusion_lab
