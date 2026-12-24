# Offline only. Stage an independently verified ONNX export. No downloads.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('nli','reranker')][string]$Task,
    [Parameter(Mandatory)][string]$Source,
    [Parameter(Mandatory)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$ModelSHA256,
    [Parameter(Mandatory)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$TokenizerSHA256,
    [Parameter(Mandatory)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$ConfigSHA256,
    [switch]$Apply
)
$ErrorActionPreference = 'Stop'
if ($Source -notmatch '^[A-Za-z]:[\\/]') {throw 'A local absolute directory is required.'}
$folder = Get-Item -LiteralPath $Source
if (-not $folder.PSIsContainer -or $folder.LinkType -or $folder.PSDrive.DisplayRoot) {throw 'Use a local directory.'}
$target = Join-Path $env:LOCALAPPDATA "UniversalGEO\Studio\models8\$Task"
if (Test-Path -LiteralPath $target) {throw 'An installation already exists. Refusing to overwrite it.'}
$pins = [ordered]@{
    'model.onnx'=$ModelSHA256.ToLowerInvariant()
    'tokenizer.json'=$TokenizerSHA256.ToLowerInvariant()
    'config.json'=$ConfigSHA256.ToLowerInvariant()
}
foreach ($file in $pins.Keys) {
    $entry = Get-Item -LiteralPath (Join-Path $folder.FullName $file)
    if ($entry.LinkType -or $entry.PSIsContainer -or $entry.Length -eq 0 -or
        (Get-FileHash -Algorithm SHA256 -LiteralPath $entry.FullName).Hash -ne $pins[$file]) {
        throw "Invalid file or digest for $file"
    }
}
if (-not $Apply) {
    Write-Output 'Verified local files. Dry run only. Supply -Apply to install the reviewed export.'
    return
}
$null = New-Item -ItemType Directory -Path $target
foreach ($file in $pins.Keys) {
    $copy = Join-Path $target $file
    [System.IO.File]::Copy((Join-Path $folder.FullName $file), $copy, $false)
    if ((Get-FileHash -LiteralPath $copy -Algorithm SHA256).Hash -ne $pins[$file]) {throw 'Copy verification failed.'}
}
[System.IO.File]::WriteAllText((Join-Path $target 'pins.json'), ($pins | ConvertTo-Json), [System.Text.UTF8Encoding]::new($false))
Write-Output "Installed local $Task assets. Runtime compatibility and accuracy are NOT_RUN."
