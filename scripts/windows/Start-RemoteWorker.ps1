param(
    [string]$Config = (Join-Path $env:LOCALAPPDATA 'ShadowCauldron/render/worker.json')
)
$ErrorActionPreference = 'Stop'
$studio = (Get-Item -LiteralPath $PSScriptRoot).Parent.Parent.FullName
$runtime = if ($env:SHADOW_COMFY) { $env:SHADOW_COMFY } else { Join-Path $studio '../../comfyui-local' }
if (-not (Test-Path -LiteralPath $Config -PathType Leaf)) {
    throw 'Enroll this worker first. See deploy/workers/README.md.'
}
& "$runtime/.venv/Scripts/python.exe" -B -u (Join-Path $studio 'scripts/remote_worker.py') $Config
exit $LASTEXITCODE
