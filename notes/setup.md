# Local setup

New isolated runtime at `C:\robotdad\media\comfyui-local`, with its own `.venv`.
Source is the official Comfy-Org/ComfyUI repository. No startup task or public
listener. Experiments use localhost port 8190 and save under this project.

Python 3.12.12. Install CUDA PyTorch from the cu130 wheel index, then Comfy's
requirements. Resolved versions and source revision are retained after qualification.
No packages are installed into existing voice or Forge environments.

Existing weights are read in place from
`C:\source\stable-diffusion-webui-forge\models`. SDXL base, Realistic Vision 5.1,
FLUX.1 dev/schnell, CLIP-L, T5 and VAEs are present. Compatibility is not established
by presence. The Forge-specific NF4 FLUX checkpoint is not assumed compatible.

Run `scripts/windows/Start-Comfy.ps1` in a terminal, then run the experiment scripts using the new
runtime's Python. Leave Comfy running between experiments, per the user's November
15 instruction. Stop with Ctrl+C when the user is done or coordinate resource needs.
An empty queue normally uses little compute but can retain loaded model memory.
No Comfy Manager or third-party custom-node packages are installed. The first grids
used core nodes only. The second round adds one locally owned study node, explicitly
allowlisted while all other custom nodes remain disabled.

The runtime shim `comfyui-local/custom_nodes/diffusion_lab/__init__.py` imports
`scripts/lab_nodes.py` from this project. Start-Comfy.ps1 names that sole allowlist
entry. The node provides seeded structured noise and a historical threshold formula
through Comfy's model-patcher API; it does not modify core source or download files.
The shim must be recreated at that path if rebuilding the runtime. Math verification
is scripts/check_lab_math.py. Reference and license notes are in
notes/threshold-perlin-reference.md and THIRD-PARTY-NOTICES.txt.

Initial load observation found Dyad at 96 percent GPU utilization with its Comfy
worker active. Ducasse had 1.8 GiB allocated of 16 GiB, no listed CUDA compute
process, and 34 percent sampled GPU utilization. These are dated observations.

## Qualified baseline

ComfyUI 0.45.0, source `e9afbccc2669677076feb08e52658f129cd8c12b`.
Python 3.12.12, torch 2.14.1+cu130, torchvision 0.29.1+cu130,
torchaudio 2.11.0+cu130. Driver 621.14. Full environment in requirements.lock.txt.
`uv pip check` passed. CUDA arange/square/sum produced 357389824.
Actual SDXL generation and retrieval passed. No training or cross-host equivalence
is established. The two initial client attempts preceded server readiness and
submitted no jobs; their empty directories are retained as setup history.

The first sandboxed server startup did not reach readiness. Running the same isolated
server outside that restriction reached localhost readiness. The client also needs
permission to connect to the loopback socket in a restricted agent session.

## Commands

From this project directory, start the server in a separate terminal.

```powershell
.\scripts\windows\Start-Comfy.ps1
```

Then submit a fresh run. Names must be unique; existing run directories are never
overwritten. The runner checks that the local queue is empty before submitting.

```powershell
$experimentPython = 'C:\robotdad\media\comfyui-local\.venv\Scripts\python.exe'
& $experimentPython .\scripts\sweep.py --name my-sampler-study
& $experimentPython .\scripts\sweep.py --name my-guidance-study --samplers euler --steps 20 --cfg 2 6 12 --seeds 20261115 20261116 20261117
```

Each run retains the model hash, exact graph, submission intent/receipt, completed
history, original PNGs and output hashes. POSTs are never automatically retried.
After uncertain submission or timeout, inspect the saved receipt and Comfy queue
before another attempt. The script does not cancel jobs or clear the global queue.
Its polling deadline is not an automatic server-side cancellation.

Open a run's index.html for clickable originals, settings and sequence previews.
The initial previews are GIF cuts and crossfades, not generated video.
