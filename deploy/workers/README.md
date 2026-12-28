# Outbound SDXL workers

The Linux studio coordinates generation through POST /render/v1 on its HTTPS origin. Each trusted worker receives the assigned recipe and the selected parent if applicable. A worker can see that material and retains local render receipts and source images. Only enroll machines you trust with members' private artwork. No shared library mount, inbound worker port or browser login is needed.

## Configuration

- Use the current private LAN proxy template and the updated Dockerfile.dockerignore on the updater host. Include the render pool and worker page in the fixed build allowlist.
- After initializing the hosted studio, provision a private /data/.workers.json owned by the studio service. Use a keys object mapping lowercase worker names to SHA-256 hex digests of separate random 48-byte URL-safe tokens, and an admins array of studio IDs. Restart while idle. Never add the tokens or rendered settings to source control.
- On each worker prepare a private worker.json with name, key (the corresponding token), origin (exact HTTPS URL without trailing slash), certificate (either the 64-character SHA-256 hex digest of the independently verified TLS leaf, or `"system"` to verify against the OS trust store with TLS 1.2+) and state (private local scratch directory). If the origin resolves inconsistently, set the optional worker.json field `address` to the studio's LAN IP or set `SHADOW_COORDINATOR_IP` on the worker service. This overrides only the TCP destination. The HTTPS hostname and certificate check still come from the configured studio. Pin rotation requires updating enrolled workers. Scratch, Comfy input and output directories can contain private material. Protect these and plan retention.
- Use the verified SDXL checkpoint from AGENTS.md. Set SHADOW_COMFY, SHADOW_CHECKPOINTS, SHADOW_COMFY_INPUT and SHADOW_COMFY_PORT to the local paths and loopback port. For a git checkout the agent reads its revision. For an archived runtime set revision to the verified source commit in worker.json.
- Run python scripts/remote_worker.py /path/to/worker.json in the Comfy environment. A worker without a service setting uses an existing loopback instance only. Keep local queues idle during qualification. A busy Comfy queue prevents new claims.
- The user units assume a dedicated root under ~/.local/share/shadow-cauldron with app, runtime, venv and comfy. Register the diffusion_lab node under comfy/custom_nodes. Set service to shadow-comfy.service for on-demand operation. Enable only shadow-render.service. The launcher shares the host GPU lock and requires Linux cgroups v2, memory pressure telemetry and nvidia-smi. Keep scripts/worker_admission.py with scripts/remote_worker.py and deploy/workers/start-comfy.sh when updating the worker.

For a Windows worker using an existing ComfyUI window, run scripts/windows/Start-RemoteWorker.ps1 with -Config pointing to the private file. It defaults to ShadowCauldron/render/worker.json under LOCALAPPDATA. Keep it running while you want this workstation available. This is separate from Start-Worker.ps1, which handles the local library.

## Admission on Linux Sparks

The outbound agent and ComfyUI launcher share the same admission check. On the 128 GB Sparks, the default startup requirement is 16 GiB of host headroom plus the expected additional job memory when known. Set SHADOW_JOB_MEMORY_GIB consistently in both units for a known workload. An unknown estimate contributes zero. The supervisor checks available memory and pressure while running. It stops its own child below 10 GiB available or on severe memory stalls. These checks use MemAvailable directly. Reclaimable cache and GPU allocations already reflected in that number are never subtracted again.

The example unit throttles above 104 GiB and sets a 110 GiB hard limit with swap disabled to protect the host during spikes between samples. ComfyUI reserves 12 GiB for offloading. Size these protections for the host before deploying elsewhere. Remove old lower MemoryHigh and MemoryMax overrides from worker drop-ins. Check the effective settings with `systemctl --user show shadow-comfy -p MemoryHigh -p MemoryMax`.

By default the GPU must be idle. To allow one trusted peer, point SHADOW_PEER_PROFILE in both units at the same private JSON file or use ~/.local/share/shadow-cauldron/peer.json. The profile can specify host and a peer object with unit, loopback port and optional model or allowed_models. The agent verifies the service process, cgroup and model readiness before sharing. A stopped peer permits solo operation. A busy peer prevents a new launch. Unknown GPU clients, missing telemetry or heavy memory pressure also prevent admission.

Run `python3 scripts/check_admission.py` offline. On the worker run `python3 scripts/worker_admission.py --preflight-only` with the same profile as the service. Add `--job-memory-gib N` to test an estimate without launching a render. After a unit change reload the user manager, then restart shadow-render.service when idle so the agent imports the new code. Verify a fresh heartbeat and qualify ordinary and custom sampler jobs before normal use.

## Operation

### GPU contention on Linux

Install `scripts/gpu_lock.py` beside `remote_worker.py` in each worker tree, including dedicated H3 installations. Provision the private file `~/.cache/comfyui-worker/gpu.lock` before starting workers. All processes sharing the GPU must use the same file. Never replace it while workers are active. Run `python3 scripts/check_gpu_lock.py` on Linux in the studio environment for an isolated contention test.

Readiness checks inspect the current lock table without taking a lock. Their answer can become stale. Each launch must still take the exclusive lock and repeat all service, resource and cancellation checks. A busy launch waits up to five seconds and logs the observed PID and process name when available. A launch that times out before any rendering starts can leave a `.gpu-deferred` marker in its fresh attempt directory. The worker keeps the same claim and heartbeat, waits for availability, confirms ownership with the coordinator and retries. The field can appear running while waiting. Comfy startup happens before a field is claimed and can retry on the next poll.

Use this pattern at the lock boundary in operator-managed Python guards for motion and edits. Keep the file open through the entire GPU operation.

```python
import gpu_lock
from pathlib import Path

def main(probe):
    if probe:
        if not gpu_lock.available():
            return 75
        return preflight()
    with gpu_lock.LOCK.open("a") as lock:
        if not gpu_lock.acquire(lock.fileno(), attempt=Path("lease.json").is_file()):
            return 75
        return guarded_render()  # includes admission and runtime supervision
```

Only use the marker for a fresh, private attempt before any output or model execution. A generic exit code, timeout or lost connection cannot authorize a replay. Install the helper and client before enabling the new guards. Restart one polling worker at a time while its renderer and any dependent units are idle. The coordinator protocol is unchanged.

Choose Auto or a machine when starting or branching a field. A pin waits for that machine. Auto selects an admitted worker with compatible model and sampler, preferring faster recent render times and warm runtimes. Each field stays together. Administration / Workers shows recent heartbeats, queue depth, model, field ID and time per image. Availability is refreshed while the page is open.

Agents heartbeat during rendering. The coordinator checks the attempt ID and image hash and acknowledges retries by index. Expired leases interrupt the field without reassigning possibly submitted prompts. Inspect the worker's lease, per-cell intent, submission and history receipts before retrying. Stop after current retains completed images. A restart does not automatically reconcile ambiguous submissions.

Run scripts/check_remote.py for synthetic routing and delivery tests and scripts/check_hosted.py under unprivileged Linux for the hosted boundary. Verify a real prompt and branch on each GPU before relying on it. The signed studio update does not install worker code or model weights.
