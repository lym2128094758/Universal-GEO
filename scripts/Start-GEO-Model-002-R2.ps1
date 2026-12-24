#Requires -Version 7.0
param(
    [switch]$PrepareOnly,
    [switch]$ReportOnly,
    [switch]$SaveCredential,
    [switch]$ResumeRateLimited,
    [string]$OutputRoot = 'D:\gpt\outputs\GEO-MODEL-002-R2-HOTFIX',
    [string]$Pilot002 = 'D:\gpt\outputs\GEO-MODEL-002-R1',
    [string]$Pilot003 = 'D:\gpt\outputs\GEO-MODEL-002-R2',
    [string]$BgeModel = $env:GEO_MODEL002_BGE_DIR
)
$ErrorActionPreference = 'Stop'
if ($PrepareOnly -and $ReportOnly) { throw '只能选择一种离线模式。' }
if ($SaveCredential -and ($PrepareOnly -or $ReportOnly)) { throw '保存凭据仅适用于真实运行。' }
if ($ResumeRateLimited -and ($PrepareOnly -or $ReportOnly)) { throw '429 恢复仅适用于真实运行。' }
if (-not $BgeModel) {
    $BgeModel = Join-Path $env:USERPROFILE '.cache\huggingface\hub\models--gpahal--bge-m3-onnx-int8\snapshots\2b34e84df040034d4b9eabb62383a87c18955822'
}
. (Join-Path $PSScriptRoot 'Geo-Model-002-Session.ps1')

Invoke-GeoModelSession -Live:(-not ($PrepareOnly -or $ReportOnly)) -SaveCredential:$SaveCredential -BgeModel $BgeModel -Work {
    param($python)
    function Run-Geo([string]$module, [string[]]$moduleArgs) {
        & $python -m $module @moduleArgs
        if ($LASTEXITCODE -ne 0) { throw "执行失败 $module ($LASTEXITCODE)" }
    }
    if ($PrepareOnly) {
        Write-Host '[预检] 现有 Pilot-002 和 Pilot-003'
        Run-Geo 'scripts.geo_model002_r1_corpus' @((Join-Path $Pilot002 '08_Pilot002新增实验'))
        Run-Geo 'scripts.geo_model002_r2_corpus' @($Pilot003,$BgeModel)
        Run-Geo 'scripts.geo_model002_r2_run' @($Pilot003,$Pilot002)
        return
    }
    $generationError = $null
    try {
        if (-not $ReportOnly) {
            $liveArgs = @('--live')
            if ($ResumeRateLimited) { $liveArgs += '--resume-rate-limited' }
            Write-Host '[真实运行] Pilot-002 · 36 族 / 72 查询'
            Run-Geo 'scripts.geo_model002_r1_run' (@($Pilot002) + $liveArgs)
            Write-Host '[真实运行] Pilot-003 · 审查 / 专项 / 单目标 / 联合'
            Run-Geo 'scripts.geo_model002_r2_run' (@($Pilot003,$Pilot002) + $liveArgs)
        }
    } catch {
        $generationError = $_
        Write-Warning '模型批次中断。将整理已保存的回执。'
    } finally {
        Remove-Item -LiteralPath 'Env:GEO_INTERN_API_KEY' -ErrorAction SilentlyContinue
    }
    Write-Host '[本地检索] Pilot-002'
    Run-Geo 'scripts.geo_model002_r1_retrieval' @($Pilot002,$BgeModel)
    Write-Host '[本地检索] Pilot-003'
    Run-Geo 'scripts.geo_model002_r2_retrieval' @($Pilot003,$BgeModel)
    Write-Host '[交付] 汇总实际回执、全文和审查包'
    Run-Geo 'scripts.geo_model002_r2_hotfix' @($OutputRoot,$Pilot002,$Pilot003,'--package')
    if ($generationError) { throw $generationError }
}
