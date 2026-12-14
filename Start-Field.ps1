$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '..\..\comfyui-local\.venv\Scripts\python.exe'
& $python (Join-Path $PSScriptRoot 'scripts\field_server.py')

