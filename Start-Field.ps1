$ErrorActionPreference = 'Stop'
$runtime = if ($env:SHADOW_COMFY) { $env:SHADOW_COMFY } else { Join-Path $PSScriptRoot '..\..\comfyui-local' }
$python = if ($env:SHADOW_PYTHON) { $env:SHADOW_PYTHON } else { Join-Path $runtime '.venv\Scripts\python.exe' }
& $python (Join-Path $PSScriptRoot 'scripts\field_server.py')
