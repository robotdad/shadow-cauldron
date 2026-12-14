$ErrorActionPreference = 'Stop'
$studio = (Get-Item -LiteralPath $PSScriptRoot).Parent.Parent.FullName
$runtime = if ($env:SHADOW_COMFY) { $env:SHADOW_COMFY } else { Join-Path $studio '..\..\comfyui-local' }
$env:SHADOW_STUDIO = $studio
$paths = if ($env:SHADOW_CHECKPOINTS) { 'model-paths.portable.yaml' } else { 'model-paths.ducasse.yaml' }
if ($env:SHADOW_CHECKPOINTS) {
    $env:SHADOW_CHECKPOINTS = (Resolve-Path -LiteralPath $env:SHADOW_CHECKPOINTS).Path
}
& "$runtime\.venv\Scripts\python.exe" "$runtime\main.py" --listen 127.0.0.1 --port 8190 --extra-model-paths-config "$studio\config\$paths" --output-directory "$studio\runs\comfy-output" --disable-auto-launch --disable-all-custom-nodes --whitelist-custom-nodes diffusion_lab --offline
exit $LASTEXITCODE
