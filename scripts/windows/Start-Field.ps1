$ErrorActionPreference = 'Stop'
$studio = (Get-Item -LiteralPath $PSScriptRoot).Parent.Parent.FullName
$runtime = if ($env:SHADOW_COMFY) { $env:SHADOW_COMFY } else { Join-Path $studio '..\..\comfyui-local' }
$python = if ($env:SHADOW_PYTHON) { $env:SHADOW_PYTHON } else { Join-Path $runtime '.venv\Scripts\python.exe' }
& $python (Join-Path $studio 'scripts\field_server.py')
exit $LASTEXITCODE
