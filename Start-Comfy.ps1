$ErrorActionPreference = 'Stop'
$runtime = if ($env:SHADOW_COMFY) { $env:SHADOW_COMFY } else { Join-Path $PSScriptRoot '..\..\comfyui-local' }
$env:SHADOW_STUDIO = $PSScriptRoot
$paths = if ($env:SHADOW_CHECKPOINTS) { 'model-paths.portable.yaml' } else { 'model-paths.yaml' }
if ($env:SHADOW_CHECKPOINTS) {
    $env:SHADOW_CHECKPOINTS = (Resolve-Path -LiteralPath $env:SHADOW_CHECKPOINTS).Path
}
& "$runtime\.venv\Scripts\python.exe" "$runtime\main.py" --listen 127.0.0.1 --port 8190 --extra-model-paths-config "$PSScriptRoot\$paths" --output-directory "$PSScriptRoot\runs\comfy-output" --disable-auto-launch --disable-all-custom-nodes --whitelist-custom-nodes diffusion_lab --offline
