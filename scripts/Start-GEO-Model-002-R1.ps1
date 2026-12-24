#Requires -Version 7.0
param(
    [switch]$PrepareOnly,
    [switch]$ReportOnly,
    [switch]$RunOnly,
    [switch]$SaveCredential,
    [string]$OutputRoot = 'D:\gpt\outputs\GEO-MODEL-002-R1'
)
$ErrorActionPreference = 'Stop'
if (@($PrepareOnly,$ReportOnly,$RunOnly).Where({$_}).Count -gt 1) { throw '只能选择一种运行模式。' }
if ($SaveCredential -and ($PrepareOnly -or $ReportOnly)) { throw '保存凭据仅适用于真实运行。' }
. (Join-Path $PSScriptRoot 'Geo-Model-002-Session.ps1')

Invoke-GeoModelSession -Live:(-not ($PrepareOnly -or $ReportOnly)) -SaveCredential:$SaveCredential -Work {
    param($python)
    & $python -m scripts.geo_model002_r1_corpus (Join-Path $OutputRoot '08_Pilot002新增实验')
    if ($LASTEXITCODE) { throw '冻结文章集核验失败。' }
    if ($PrepareOnly) {
        & $python -m scripts.geo_model002_r1_run $OutputRoot
        if ($LASTEXITCODE) { throw '实库预检中断。' }
        return
    }
    $runExit = 0
    if (-not $ReportOnly) {
        & $python -m scripts.geo_model002_r1_run $OutputRoot --live
        $runExit = $LASTEXITCODE
    }
    Remove-Item -LiteralPath 'Env:GEO_INTERN_API_KEY' -ErrorAction SilentlyContinue
    if ($RunOnly) {
        if ($runExit) { throw '真实实验中断，已保存逐篇记录。' }
        return
    }
    $bge = $env:GEO_MODEL002_BGE_DIR
    if (-not $bge) {
        $bge = Join-Path $env:USERPROFILE '.cache\huggingface\hub\models--gpahal--bge-m3-onnx-int8\snapshots\2b34e84df040034d4b9eabb62383a87c18955822'
    }
    $evalExit = 1
    if (Test-Path -LiteralPath (Join-Path $bge 'model_quantized.onnx') -PathType Leaf) {
        & $python -m scripts.geo_model002_r1_retrieval $OutputRoot $bge
        $evalExit = $LASTEXITCODE
    }
    & $python -m scripts.geo_model002_r1_report $OutputRoot
    if ($LASTEXITCODE) { throw '汇总中断，已保留逐篇记录。' }
    & $python -m scripts.geo_model002_r1_delivery $OutputRoot
    if ($LASTEXITCODE) { throw '审查包验证未通过。' }
    if ($runExit -or $evalExit) { throw '已保存阶段报告。请查看失败记录后在原目录续跑。' }
}
