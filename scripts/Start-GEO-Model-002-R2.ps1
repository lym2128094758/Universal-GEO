#Requires -Version 7.0
param(
    [switch]$PrepareOnly,
    [switch]$ReportOnly,
    [string]$OutputRoot = 'D:\gpt\outputs\GEO-MODEL-002-R2',
    [string]$Pilot002 = 'D:\gpt\outputs\GEO-MODEL-002-R1',
    [string]$BgeModel = (Join-Path $env:USERPROFILE '.cache\huggingface\hub\models--gpahal--bge-m3-onnx-int8\snapshots\2b34e84df040034d4b9eabb62383a87c18955822')
)
$ErrorActionPreference = 'Stop'
if ($PrepareOnly -and $ReportOnly) { throw '只能选择一种离线模式。' }
$repo = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repo '.venv\Scripts\python.exe'
$original = @{}
foreach ($name in 'GEO_TEST_ADMIN_DATABASE_URL','GEO_INTERN_MODEL','GEO_INTERN_BASE_URL','PYTHONUTF8') {
    $original[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}
function Run-Geo([string]$module, [string[]]$moduleArgs) {
    & $python -m $module @moduleArgs
    if ($LASTEXITCODE -ne 0) { throw "执行失败 $module ($LASTEXITCODE)" }
}
Push-Location -LiteralPath $repo
try {
    $env:PYTHONUTF8 = '1'
    $env:GEO_TEST_ADMIN_DATABASE_URL = 'postgresql+psycopg://geo_model002_local@127.0.0.1:55602/postgres'
    $env:GEO_INTERN_MODEL = 'deepseek-v4.1-flash-1214'
    $env:GEO_INTERN_BASE_URL = 'https://discovery-api.intern-ai.org.cn/v1'
    if (-not ($PrepareOnly -or $ReportOnly)) {
        if (-not $env:GEO_INTERN_API_KEY) { throw '当前进程缺少已授权的端砚环境配置。' }
        & (Join-Path $PSScriptRoot 'Start-GEO-Model-002-R1.ps1') -OutputRoot $Pilot002 -RunOnly
        Run-Geo 'scripts.geo_model002_r2_run' @($OutputRoot,$Pilot002,'--live')
    }
    Run-Geo 'scripts.geo_model002_r2_audit' @($Pilot002,$OutputRoot,$BgeModel)
    Run-Geo 'scripts.geo_model002_r2_corpus' @($OutputRoot,$BgeModel)
    if (-not $ReportOnly) {
        Run-Geo 'scripts.geo_model002_r2_run' @($OutputRoot,$Pilot002)
    }
    if (-not $PrepareOnly) {
        Run-Geo 'scripts.geo_model002_r1_retrieval' @($Pilot002,$BgeModel)
        Run-Geo 'scripts.geo_model002_r2_retrieval' @($OutputRoot,$BgeModel)
        Run-Geo 'scripts.geo_model002_r2_delivery' @($OutputRoot,$Pilot002)
    }
} finally {
    foreach ($name in $original.Keys) {
        [Environment]::SetEnvironmentVariable($name, $original[$name], 'Process')
    }
    Pop-Location
}
