param([switch]$Database)
$ErrorActionPreference='Stop'
$state=Join-Path $env:LOCALAPPDATA 'UniversalGEO\Studio'
if(Test-Path "$state\service.pid"){
    $serviceId=[int](Get-Content "$state\service.pid")
    $app=Get-Process -Id $serviceId -ErrorAction SilentlyContinue
    if($app) {
        $procs=Get-CimInstance Win32_Process -Filter "ProcessId = $serviceId OR ParentProcessId = $serviceId" | Where-Object { $_.CommandLine -match '-m geo\.studio serve' }
        if(!$procs){throw 'PID not owned by Studio'}
        foreach ($proc in $procs) {Set-Content -Encoding ascii -LiteralPath "$state\stop-$($proc.ProcessId)" -Value 'stop'}
        if(!$app.WaitForExit(16000)){throw 'Studio did not acknowledge shutdown'}
    }
    Remove-Item -LiteralPath "$state\service.pid"
}
if($Database){ & "$PSScriptRoot\scripts\Geo-Database.ps1" -Stop }
Write-Host 'GEO Studio stopped'
