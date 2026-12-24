param([switch]$NoBrowser,[switch]$Demo,[switch]$Install)
$ErrorActionPreference = 'Stop'
$timer=[Diagnostics.Stopwatch]::StartNew()
$env:PYTHONUTF8='1'
$env:PYTHONPATH=$PSScriptRoot
$py=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$state=Join-Path $env:LOCALAPPDATA 'UniversalGEO\Studio'
$url='http://127.0.0.1:8763'
Push-Location -LiteralPath $PSScriptRoot
try {
    if ($Install -or !(Test-Path $py)) {
        $uv=Join-Path $HOME '.local\bin\uv.exe'
        if (!(Test-Path $uv)) { $uv='uv' }
        & $uv sync --locked --extra local-models
        if ($LASTEXITCODE) { throw 'uv sync failed' }
    }
    . "$PSScriptRoot\scripts\Geo-Database.ps1"
    $ready=$false
    if (Test-Path "$state\service.pid") {
        $serviceId=[int](Get-Content "$state\service.pid")
        if (Get-Process -Id $serviceId -ErrorAction SilentlyContinue) {
            try { $ready=(Invoke-RestMethod "$url/api/system" -TimeoutSec 2).db -eq 'geo_offline' } catch { $ready=$false }
        }
    }
    if (!$ready) {
        & $py -m geo.studio migrate
        if ($LASTEXITCODE) { throw 'Migration failed' }
        $app=Start-Process -FilePath $py -ArgumentList '-m geo.studio serve' -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -RedirectStandardOutput "$state\studio.log" -RedirectStandardError "$state\studio-error.log" -PassThru
        Set-Content -Encoding ascii -LiteralPath "$state\service.pid" -Value $app.Id
        for ($i=0;$i -lt 45;$i++) {
            if ($app.HasExited) { throw "Startup failed. Check $state\studio-error.log" }
            try { $ready=(Invoke-RestMethod "$url/api/system" -TimeoutSec 2).db -eq 'geo_offline' } catch { $ready=$false }
            if ($ready) {break}
            Start-Sleep -Milliseconds 400
        }
    }
    if (!$ready) {throw "Service unavailable. Check $state\studio-error.log"}
    if ($Demo) {$url += '/?demo=1'}
    if (!$NoBrowser) {Start-Process $url}
    Set-Content -Encoding ascii -LiteralPath "$state\startup-ms.txt" -Value $timer.ElapsedMilliseconds
    Write-Host "GEO Studio $url"
} finally { Pop-Location }
