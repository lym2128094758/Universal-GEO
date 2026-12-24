param([switch]$PrepareOnly)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repo '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Project virtual environment not found. Run uv sync --locked.'
}
$state = Join-Path $env:LOCALAPPDATA 'UniversalGEO\GEO-MODEL-001-B'
$cluster = Join-Path $state 'r1-isolated-pg'
$envNames = @('GEO_INTERN_API_KEY', 'GEO_INTERN_BASE_URL', 'GEO_INTERN_MODEL', 'GEO_DATABASE_URL', 'PYTHONUTF8')
$saved = @{}
foreach ($name in $envNames) { $saved[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$mutex = [Threading.Mutex]::new($false, "Global\UniversalGEO-Model001B-$sid")
$locked = $false
$started = $false
$located = $false
try {
    try { $locked = $mutex.WaitOne(0) }
    catch [Threading.AbandonedMutexException] { $locked = $true }
    if (-not $locked) { throw 'A GEO-MODEL-001-B launcher is already active.' }
    Remove-Item -LiteralPath 'Env:GEO_INTERN_API_KEY' -ErrorAction SilentlyContinue
    $locations = @($env:GEO_MODEL_TEST_PG_BIN)
    if ($installed = Get-Command pg_ctl.exe -ErrorAction SilentlyContinue) {
        $locations += Split-Path -Parent $installed.Source
    }
    $locations += @(Get-ChildItem -LiteralPath $env:TEMP -Directory -Filter 'geo-wp03-*' |
        ForEach-Object { Join-Path $_.FullName 'bin' })
    $locations += Join-Path $env:ProgramFiles 'PostgreSQL\18\bin'
    foreach ($location in $locations) {
        if (-not $location) { continue }
        $control = Join-Path $location 'pg_ctl.exe'
        $init = Join-Path $location 'initdb.exe'
        if ((Test-Path -LiteralPath $control) -and (Test-Path -LiteralPath $init) -and
            ((& $control --version) -match 'PostgreSQL\) 18\.')) {
            $located = $true
            break
        }
    }
    if (-not $located) { throw 'PostgreSQL 18 binaries not found.' }
    New-Item -ItemType Directory -Force -Path $state | Out-Null
    if (-not (Test-Path -LiteralPath (Join-Path $cluster 'PG_VERSION'))) {
        & $init -D $cluster -U geo_model_b_local --auth-host=sspi --auth-local=reject -E UTF8 --no-locale *> $null
        if ($LASTEXITCODE) { throw 'Isolated PostgreSQL initialization failed.' }
    }
    $login = [Security.Principal.WindowsIdentity]::GetCurrent().Name.Split('\')[-1]
    if ($login -notmatch '^[A-Za-z0-9_.-]+$') { throw 'Windows account name cannot be mapped safely.' }
    Set-Content -Encoding ascii -LiteralPath (Join-Path $cluster 'pg_ident.conf') -Value "geo_local $login geo_model_b_local"
    Set-Content -Encoding ascii -LiteralPath (Join-Path $cluster 'pg_hba.conf') -Value 'host all geo_model_b_local 127.0.0.1/32 sspi map=geo_local include_realm=0'
    $startSettings = @{
        FilePath = $control
        WindowStyle = 'Hidden'
        PassThru = $true
        ArgumentList = ('start -D "{0}" -l "{1}" -o "-h 127.0.0.1 -p 55601" -w -t 15' -f $cluster, (Join-Path $state 'r1-postgres.log'))
        RedirectStandardOutput = Join-Path $state 'r1-start.log'
        RedirectStandardError = Join-Path $state 'r1-start-error.log'
    }
    $starter = Start-Process @startSettings
    if (-not $starter.WaitForExit(20000) -or $starter.ExitCode -ne 0) {
        throw 'Could not start the dedicated PostgreSQL instance on loopback port 55601.'
    }
    $started = $true
    Push-Location -LiteralPath $repo
    try {
        $env:PYTHONUTF8 = '1'
        $env:GEO_DATABASE_URL = 'postgresql+psycopg://geo_model_b_local@127.0.0.1:55601/geo_test_model_001b'
        & $python -c 'import psycopg; c=psycopg.connect(host="127.0.0.1",port=55601,user="geo_model_b_local",dbname="postgres",autocommit=True,connect_timeout=3); c.execute("CREATE DATABASE geo_test_model_001b") if not c.execute("SELECT 1 FROM pg_database WHERE datname=%s",("geo_test_model_001b",)).fetchone() else None' 2>$null
        if ($LASTEXITCODE) { throw 'Could not open the dedicated test database.' }
        & $python -m scripts.geo_model_test prepare
        if ($LASTEXITCODE) { throw 'Preparation stopped. Keep any existing reservation or receipt for reconciliation.' }
        if ($PrepareOnly) { return }
        if ($saved['GEO_INTERN_API_KEY']) { $env:GEO_INTERN_API_KEY = $saved['GEO_INTERN_API_KEY'] }
        if (-not $env:GEO_INTERN_API_KEY) {
            $entered = Read-Host 'New Intern InkStone API key' -AsSecureString
            $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($entered)
            try {
                $env:GEO_INTERN_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr).Trim()
            } finally {
                [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
                $entered.Dispose()
            }
        }
        if (-not $env:GEO_INTERN_API_KEY) { throw 'No credential was entered.' }
        $env:GEO_INTERN_BASE_URL = 'https://discovery-api.intern-ai.org.cn/v1'
        $env:GEO_INTERN_MODEL = 'deepseek-v4.1-flash-1214'
        & $python -m scripts.geo_model_test probe
        if ($LASTEXITCODE) { throw 'Probe stopped. Check the displayed status before continuing.' }
    } finally { Pop-Location }
} finally {
    foreach ($name in $envNames) {
        if ($null -eq $saved[$name]) {
            Remove-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue
        } else {
            [Environment]::SetEnvironmentVariable($name, $saved[$name], 'Process')
        }
    }
    $saved.Clear()
    if ($started) {
        & $control stop -D $cluster -m fast -w -t 15 *> $null
    }
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
