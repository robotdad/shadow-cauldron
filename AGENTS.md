# Shadow Cauldron agent guide

Read README.md first. Use [the UX review](notes/shadow-cauldron-ux.md) for design direction, [the field API](notes/field-api.md) for actions and [setup history](notes/setup.md) for the original workstation. The directory name and /diffusion-experiments/ URL prefix are compatibility identifiers. Preserve old links and receipts.

## Working agreement

- Work in this repository. Keep Git commits local until push or release publication is explicitly requested. Inspect staged files. Keep models, generated catalogs, virtual environments, private notes, logs, credentials and runs out of commits. Back up artwork independently of Git. Preserve the full run tree, its original inputs, the generated catalog and any linked external sources.
- Preserve original media and receipts. Create descendants. Keep an artist's observation separate from recorded parameters. Distinguish inputs used as pixels, geometry, masks, palettes and suggested settings. Never imply that a sampler replay used the selected pixels.
- Keep the image wall quiet. Use Incantation for a proposed reusable creative recipe. Retain plain verbs for actions. An experiment note is a browser record, a draft URL is a server snapshot, and a run has actual outputs. Hosted image stars persist by studio. Shared stars identify the contributor. Personal stars stay private. Local stars remain browser data. Use Curiosities only for explicit collection requests and include technique and ancestry.
- Do not move an existing runtime or model store. On the original workstation preserve the installed node shim and existing services. Machine administration and remote hosts have separate owners.

## First run on a new machine

The CPU studio uses Python 3.12, Pillow and NumPy. No model, GPU, Node build or historical archive is needed for the starter field. See README.md for commands. Use the starter initializer only in a fresh checkout. It creates six procedural images under runs/fields/starter and an ignored field-guide/catalog.js. It refuses an existing catalog, starter or live manifest. If a catalog goes missing in an existing installation, recover its backup. The historical build.cjs requires original SDXL and sibling LTX records. Do not run it on a starter library.

## Installed CLI and packaging

Build with `uv build --no-sources --python 3.12`. Inspect both archives in dist before distribution. The allowlist in pyproject.toml maps scripts and static assets into the installed package. Keep the dependency pins aligned with requirements-studio.txt. Use a regular wheel install for the CLI and run the source scripts directly for development.

Test the wheel in a fresh environment. On macOS or Linux, activate it and run `python scripts/check_install.py` with loopback port 8191 free. This checks initialization, overwrite refusal, HTTP assets, printing, restart and branching. On Windows use a disposable directory with `shadow-cauldron --home PATH init` and run the existing studio checks. The installed default library is ~/.shadow-cauldron. Never initialize over a historical checkout or run two processes of the same role on one library.

## Optional local SDXL on Windows

The tested reference workstation uses an RTX 4080 with 16 GiB of VRAM, 768 × 768 images, Python 3.12.12, PyTorch 2.14.1+cu130 and ComfyUI revision `e9afbccc2669677076feb08e52658f129cd8c12b`. This describes one working system. It is not a minimum hardware specification or a portability guarantee.

1. Use a separate Git checkout of [ComfyUI](https://github.com/Comfy-Org/ComfyUI) and a dedicated .venv in that checkout. For a new setup select the recorded revision, install CUDA PyTorch appropriate to the host, then the checkout's requirements. Check pip dependencies and CUDA before attempting generation. The workstation freeze in notes/requirements.lock.txt is historical evidence. Keep unrelated runtimes separate.
2. Obtain the SDXL base checkpoint from the [model publisher](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/tree/main) under its applicable terms or use an existing local file. Place `sd_xl_base_1.0_0.9vae.safetensors` directly inside the checkpoint directory. The qualified file SHA-256 is `e6bb9ea85bbf7bf6478a7c6d18b71246f22e95d41bcdd80ed40aa212c33cfeff`. Avoid duplicate names across Comfy search paths. Historical replay checks the digest. Never rename unrelated weights to satisfy this check. Other installed models have not been qualified for this graph.
3. In the ComfyUI and worker terminals, set absolute paths for this session. Run from the studio repository. The launcher sets SHADOW_STUDIO for its child. SHADOW_PYTHON is optional for a separate CPU studio environment. Otherwise Start-Field uses the Comfy .venv. Without overrides the original workstation layout remains in effect.

```powershell
$env:SHADOW_COMFY = 'D:\Art\ComfyUI'
$env:SHADOW_CHECKPOINTS = 'D:\Art\models\checkpoints'
$python = Join-Path $env:SHADOW_COMFY '.venv\Scripts\python.exe'
& $python -m pip check
& $python -c "import torch; print(torch.cuda.is_available(), torch.version.cuda)"
git -C $env:SHADOW_COMFY rev-parse HEAD
Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $env:SHADOW_CHECKPOINTS 'sd_xl_base_1.0_0.9vae.safetensors')
```

4. On a **new** installation, install the bundled entry point once. If one already exists, inspect it and preserve working installations. The new shim expects Start-Comfy.ps1 to provide SHADOW_STUDIO. It imports this checkout's scripts/lab_nodes.py. Leave other custom nodes disabled for the reference setup.

```powershell
$node = Join-Path $env:SHADOW_COMFY 'custom_nodes\diffusion_lab'
if (Test-Path -LiteralPath $node) { throw 'Existing node found. Inspect before changing it.' }
Copy-Item -LiteralPath .\comfy_node\diffusion_lab -Destination $node -Recurse
```

5. Check existing listeners first. Run .\scripts\windows\Start-Comfy.ps1 for inference on loopback 8190, .\scripts\windows\Start-Worker.ps1 for the independent queue consumer, and .\scripts\windows\Start-Field.ps1 for the studio on 8191 in separate terminals. The worker and ComfyUI must agree about model paths and input files. The worker and web server must use the same checkout, storage configuration and local queue directory. Keep one worker per checkout. Never stop an active render. Check readiness using read-only requests.

```powershell
Invoke-RestMethod 'http://127.0.0.1:8190/queue'
(Invoke-RestMethod 'http://127.0.0.1:8190/object_info/LabStudySampler').LabStudySampler.display_name
(Invoke-RestMethod 'http://127.0.0.1:8190/object_info/CheckpointLoaderSimple').CheckpointLoaderSimple.input.required.ckpt_name[0]
Invoke-RestMethod 'http://127.0.0.1:8191/api/worker'
Invoke-RestMethod 'http://127.0.0.1:8191/api/fields' | Select-Object id,status
```

A file on disk or a healthy listener alone does not establish working inference. For an authorized live generation and branch test, scripts/check_live_worker.py --render creates a two-seed field and a two-image Evolve child. Check the PNGs, model digest, receipts and parent. For one cell, submit a single value using field_client.py instead. Test Seed with geometry separately to exercise LabStudySampler. Check the queue and saved intent before retrying an uncertain submission. Do not clear someone else's queue. The SDXL worker and the field server load Python modules at startup. After edits coordinate a restart when idle and report the revision actually exercised.

## Agent workflow and checks

- When the artist wants you to lead from an idea, start with the conversation. Offer distinct visual directions, choose a promising first experiment and write the brief, prompts and settings yourself. Use [idea drafts](notes/field-api.md#start-with-an-idea) before any image exists. When asked to run the exploration, inspect actual results, make a selection, branch and return a small comparison with a recommendation. Keep the artist's comments distinct from your judgment. No starting link or technical recipe is required from the artist.
- For a hosted personal link use [agent_client.py pairing](notes/field-api.md#pair-a-personal-agent). Verify the origin and user with the artist and check `whoami`. Let the artist approve the public code in Personal. Never copy browser credentials. Start only requested jobs. Keep results in Personal. Run scripts/check_agent.py for a disposable round trip.
- For a local studio link use scripts/field_client.py resolve with the URL quoted. Inspect the chosen image and lineage before changing the experiment. Use plan to check axes and count. Use draft to hand back settings for inspection. Use start only for requested runs. Observe status until completion. Stop after current leaves the in-flight worker job alone. Print requests use /api/print as described in notes/field-api.md.
- Run scripts/check_studio.py for a temporary CPU library, overwrite protection, URL resolution, printing and planning with unavailable model paths. Run scripts/check_fields.py against the actual library to verify existing work. Historical diffusion checks also require the configured worker checkout, checkpoint and retained inputs. scripts/check_lab_math.py needs the original historical reference tree. Use Node syntax checks and browser walkthroughs for interface changes.
- For image exports consider embedded prompts, inputs, private conversation history and file paths. Explicitly inspect anything intended for external sharing. A copied local URL only identifies work on this installation.

## Ideogram transforms

For an image link, resolve the selected file and check `GET /api/worker` for `ideogram: true`. Use the same plan/start calls as the Transform dialog. See [instructions and reference roles](notes/field-api.md#ideogram-transforms). Use one instruction per intended change. Keep the ordered list and seed in the recipe. A sequence uses the previous result. With independent edits, every instruction uses the same original. A second reference stays fixed. A requested edit may return an unchanged image, so compare hashes. When a request is uncertain inspect the existing field and assignment before retrying.

## Future boundaries

Keep the UI, agent API and execution destination separable. Express the requested operation and input roles independently of a worker. Keep execution receipts specific to the backend. The current adapter assumes a local Comfy input directory and local HTTP endpoint. For hosted generation read deploy/workers/README.md and run scripts/check_remote.py. Keep worker enrollment files private. Verify the image, parent hash and receipt through the hosted studio after a deployment. Coordinate with its owner. A local task grants no remote administration authority.

Future hosted model adapters, including OpenAI or Nano Banana, are deferred. They should expose capabilities, disclose inputs and estimated cost before submission, and keep provider keys out of browser state, URLs and receipts. Never silently substitute a remote model for a local one.

Keep the current service loopback-only. A future Tailscale collaboration session for Jay needs an explicitly scoped library and separate permissions for viewing, downloading and submitting work. Review origin handling, authentication, resource limits and private metadata before enabling access. Do not expose the Comfy worker or forward the current unrestricted personal archive.

## Library locations

Read GET /api/storage on the local host or inspect the ignored shadow.local.json before changing storage. Use scripts/storage.py for field references. Do not assume a relative browser URL points to a physical directory below the checkout. Keep machine paths and library files out of Git. New storage roots require an idle restart. Use scripts/check_storage.py for isolated testing. Never submit an actual collection as a connectivity test.

## Studio scope and identity

Keep the trusted workstation endpoint and authenticated member endpoint loopback only. Read the README section on personal and shared studios. Resolve shared URLs through scripts/field_client.py. Check both spaces and all members for active work before restarting. A single studio's GET /api/fields only lists that studio. A local agent acts as the workstation owner. Never infer permission to publish a copy or submit a shared generation from permission to inspect a private image. Never retrieve member passwords. Test with scripts/check_studios.py using temporary users and libraries. Keep origin.json private and preserve the snapshot boundary in collectors, derived images, drafts and direct media URLs.

## Hosted pilot and disposable development

See [Machine accounts and the hosted studio pilot](notes/host-auth.md) for the isolated Linux service, local development on port 8194 and verification steps. Keep hosted and workstation data separate. Never forward the workstation endpoints or mount a hosted data root into the development server.

For Borges studio releases, follow [deploy/updates/README.md](deploy/updates/README.md). `companion.py` checks that the signed bundle matches the host's installed `Dockerfile.dockerignore` exactly; do not add or remove files in `deploy/Dockerfile.dockerignore` without coordinating a host-side update first. Worker code (`scripts/remote_worker.py` and its helpers) updates on worker hosts separately from studio image releases.
