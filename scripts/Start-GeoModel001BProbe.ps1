param(
    [switch]$ConfirmOutputLimit
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repo '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Run uv sync --locked from the project first.'
}
Push-Location -LiteralPath $repo
try {
    $probeArgs = @('-m', 'scripts.geo_model_001b_probe')
    if ($ConfirmOutputLimit) { $probeArgs += '--confirm-output-limit' }
    & $python @probeArgs
    if ($LASTEXITCODE) { throw 'The probe stopped. Check the status above before any further requests.' }
} finally {
    Pop-Location
}
