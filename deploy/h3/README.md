# H3 Motion worker

The dedicated outbound worker accepts only `h3-flow-v1`. Existing LTX and SDXL workers can continue polling independently. Keep a separate enrollment, state directory and process for H3. A machine can host both agents when they use the same GPU lock and admission policy.

## Runtime

The tested Linux worker uses ComfyUI `a75193d3fb7218b5bc53d8be6f2542a6cbcc5def`, the [H3 experiment nodes](https://github.com/Kentskooking/ComfyUI-MiniMaxH3-Experiment/tree/e5d518a8c27c945ec2995fa76873b1f7055cfe99) and the files in [models.sha256](models.sha256). The [model set](https://huggingface.co/Comfy-Org/MiniMax-H3/tree/7361244d1a5a44bb6d1b3e72b9b2fe3d7bba968e) and [motion adapter](https://huggingface.co/kentskooking/MiniMax-H3-Motion-LoRAs/tree/3333a61568f6979300f3a5f6b175eac75416039d) are installed separately under their upstream terms. No custom node, model or credential ships with the studio.

Set `SHADOW_H3_HOME` to the absolute path of a private runtime with the following layout.

- `models/` as listed in the manifest and `custom_nodes/h3_experiments/` at the pinned revision. Only trusted offline nodes should be present. The worker links these directories into a fresh attempt folder.
- `config.sh` owned by the operator. Set `D` to the runtime directory, `root` to the managed worker directory containing `comfy-worker-admission.py`, `release` to the Comfy checkout and `py` to the Comfy interpreter. Export `COMFY_PEER_PROFILE`, `HF_HUB_OFFLINE=1`, `PYTHONDONTWRITEBYTECODE=1` and any required compiler include paths. Use absolute paths.
- A managed supervisor able to preflight and monitor the job, the existing `~/.cache/comfyui-worker/gpu.lock`, systemd user scopes, FFmpeg with libx264 and ffprobe. The guard checks the host's creative and inference services and requires 200 GiB disk headroom. Adapt these checks with the host owner before using a different host.

## Qualification and operation

For a persistent installation use the [user service](shadow-h3.service). Under `~/.local/share/shadow-cauldron/h3`, place the separate worker checkout in `app`, point `python` at the qualified interpreter and `runtime` at the qualified runtime. Use a private state directory outside the checkout. Install the unit under `~/.config/systemd/user` after enrollment. The unit and each transient render scope use the same memory limits. Test admission on the target before enabling it.

The coordinator reports `h3State` on `GET /api/worker`. A ready worker can claim a job. Busy workers accept queued work through the coordinator. Offline means no recent H3 heartbeat. The existing `h3` capability stays true for both ready and busy workers.

1. From the runtime directory verify the files with `sha256sum -c /path/to/deploy/h3/models.sha256`. Run `python scripts/check_h3.py` in the source checkout with the studio dependencies and FFmpeg tools. This uses synthetic frames on CPU.
2. Use `h3_worker.stage` on a test recipe in a new private attempt directory. Run `bash /path/to/deploy/h3/launch.sh check` from there for CPU validation. For a live test use a **fresh** attempt and run `bash /path/to/deploy/h3/launch.sh once` in a transient user scope during an admitted window. Check both open and closed outputs, decoded counts, poster, receipt and cleanup. Mark successful qualification with `verified-h3-v1` in the runtime directory. Requalify on a model, custom node or runtime change.
3. Use the [worker enrollment procedure](../workers/README.md) with a distinct name, key and private state path. Deploy the scripts directory and this directory together on the worker. Run `python scripts/h3_worker.py /path/to/private-worker.json --once` for one poll, or omit `--once` for the loop. It uses the existing outbound TLS client. Protect attempt folders as private media. They contain the guides, prompts, output frames, logs and receipt.
4. The worker advertises busy when the GPU is unavailable. It checks admission again under the nonblocking creative lock before inference. Backfill preemption is external to the agent. If a window is needed, use the infrastructure owner's bounded reservation procedure and release it after the job. No broker credentials belong in Shadow Cauldron. The runtime releases the GPU before CPU encoding. Cancellation or lost heartbeat signals the attempt to stop. A failed lease requires an explicit retry.

The studio uses a system FFmpeg or the binary supplied by `imageio-ffmpeg` for rotating and repeating finished clips. The original MP4 always downloads directly. Check binary availability and redistribution terms when building a studio image. The local tests do not enroll a hosted worker or change a live studio.
