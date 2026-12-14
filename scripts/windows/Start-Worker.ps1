$ErrorActionPreference = 'Stop'
$studio = (Get-Item -LiteralPath $PSScriptRoot).Parent.Parent.FullName
$runtime = if ($env:SHADOW_COMFY) { $env:SHADOW_COMFY } else { Join-Path $studio '..\..\comfyui-local' }
& "$runtime\.venv\Scripts\python.exe" -u (Join-Path $studio 'scripts\field_worker.py')
exit $LASTEXITCODE
