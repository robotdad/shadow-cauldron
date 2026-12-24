# Outbound SDXL workers

The Linux studio coordinates generation through POST /render/v1 on its HTTPS origin. Each trusted worker receives the assigned recipe and the selected parent if applicable. A worker can see that material and retains local render receipts and source images. Only enroll machines you trust with members' private artwork. No shared library mount, inbound worker port or browser login is needed.

## Configuration

- Use the current private LAN proxy template and the updated Dockerfile.dockerignore on the updater host. Include the render pool and worker page in the fixed build allowlist.
- After initializing the hosted studio, provision a private /data/.workers.json owned by the studio service. Use a keys object mapping lowercase worker names to SHA-256 hex digests of separate random 48-byte URL-safe tokens, and an admins array of studio IDs. Restart while idle. Never add the tokens or rendered settings to source control.
- On each worker prepare a private worker.json with name, key (the corresponding token), origin (exact HTTPS URL without trailing slash), certificate (either the 64-character SHA-256 hex digest of the independently verified TLS leaf, or `"system"` to verify against the OS trust store with TLS 1.2+) and state (private local scratch directory). If the origin resolves inconsistently, set the optional worker.json field `address` to the studio's LAN IP or set `SHADOW_COORDINATOR_IP` on the worker service. This overrides only the TCP destination. The HTTPS hostname and certificate check still come from the configured studio. Pin rotation requires updating enrolled workers. Scratch, Comfy input and output directories can contain private material. Protect these and plan retention.
- Use the verified SDXL checkpoint from AGENTS.md. Set SHADOW_COMFY, SHADOW_CHECKPOINTS, SHADOW_COMFY_INPUT and SHADOW_COMFY_PORT to the local paths and loopback port. For a git checkout the agent reads its revision. For an archived runtime set revision to the verified source commit in worker.json.
- Run python scripts/remote_worker.py /path/to/worker.json in the Comfy environment. A worker without a service setting uses an existing loopback instance only. Keep local queues idle during qualification. A busy Comfy queue prevents new claims.
- The systemd user examples assume a dedicated root under ~/.local/share/shadow-cauldron with app, runtime, venv, comfy and the host-managed comfy-worker-guard.py. Register the diffusion_lab node under comfy/custom_nodes. Set service to shadow-comfy.service for on-demand operation. Enable only shadow-render.service. The example requires a cooperating host GPU lock, no foreign CUDA processes and 96 GiB of available system memory. Install only on a host with those controls and the matching supervisor. Do not replace existing inference services.

For a Windows worker using an existing ComfyUI window, run scripts/windows/Start-RemoteWorker.ps1 with -Config pointing to the private file. It defaults to ShadowCauldron/render/worker.json under LOCALAPPDATA. Keep it running while you want this workstation available. This is separate from Start-Worker.ps1, which handles the local library.

## Optional small peer on Linux

The default Spark launcher requires an idle GPU. A separately qualified host can set SHADOW_PEER_PROFILE in both Shadow user units to the same private JSON path. Use the exact hostname in host, the approved user unit in unit, a loopback /ready port in port, and the exact loaded small model ID in model. This profile is specific to the supported readiness contract and unified cgroup layout. It refuses unidentified peers, absent model verification and ambiguous observations.

Use a shadow-comfy.service drop-in with MemoryHigh=24G, MemoryMax=32G and MemorySwapMax=0 for this profile. Keep the creative worker lock. The optional supervisor checks host headroom, the exact service cgroups, model identity, CUDA process membership and memory. It stops its own child on observation failure, a different GPU job, peer growth to 8 GiB, Shadow reaching 24 GiB or available host memory below 48 GiB. Keep the 96 GiB launch threshold. These are sampled controls. They cannot guarantee GPU isolation or interactive latency.

Run scripts/check_admission.py, measure an isolated baseline, repeat with the peer and verify ordinary and custom sampler jobs before enabling normal pulls. Stop only the dedicated Shadow instance when idle. To return to exclusive admission remove the profile settings from both units and reload the user manager.

## Operation

Choose Auto or a machine when starting or branching a field. A pin waits for that machine. Auto selects an admitted worker with compatible model and sampler, preferring faster recent render times and warm runtimes. Each field stays together. Administration / Workers shows recent heartbeats, queue depth, model, field ID and time per image. Availability is refreshed while the page is open.

Agents heartbeat during rendering. The coordinator checks the attempt ID and image hash and acknowledges retries by index. Expired leases interrupt the field without reassigning possibly submitted prompts. Inspect the worker's lease, per-cell intent, submission and history receipts before retrying. Stop after current retains completed images. A restart does not automatically reconcile ambiguous submissions.

Run scripts/check_remote.py for synthetic routing and delivery tests and scripts/check_hosted.py under unprivileged Linux for the hosted boundary. Verify a real prompt and branch on each GPU before relying on it. The signed studio update does not install worker code or model weights.
