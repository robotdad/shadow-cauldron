$ErrorActionPreference = 'Stop'
$runtime = if ($env:SHADOW_COMFY) { $env:SHADOW_COMFY } else { Join-Path $PSScriptRoot '..\..\comfyui-local' }
& "$runtime\.venv\Scripts\python.exe" -u (Join-Path $PSScriptRoot 'scripts\field_worker.py')
exit $LASTEXITCODE
