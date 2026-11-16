$ErrorActionPreference = 'Stop'
$runtime = 'C:\robotdad\media\comfyui-local'
& "$runtime\.venv\Scripts\python.exe" "$runtime\main.py" --listen 127.0.0.1 --port 8190 --extra-model-paths-config "$PSScriptRoot\model-paths.yaml" --output-directory "$PSScriptRoot\runs\comfy-output" --disable-auto-launch --disable-all-custom-nodes --whitelist-custom-nodes diffusion_lab --offline
