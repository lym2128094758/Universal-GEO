param([switch]$Stop)
$ErrorActionPreference = 'Stop'
$state = Join-Path $env:LOCALAPPDATA 'UniversalGEO\Studio'
$cluster = Join-Path $state 'pg'
$locations = @($env:GEO_MODEL_TEST_PG_BIN, (Join-Path $state 'runtime\bin'), (Join-Path $env:ProgramFiles 'PostgreSQL\18\bin'))
$locations += @(Get-ChildItem -LiteralPath $env:TEMP -Directory -Filter 'geo-wp03-*' | ForEach-Object { Join-Path $_.FullName 'bin' })
$bin = $locations | Where-Object { $_ -and (Test-Path "$_\pg_ctl.exe") -and (Test-Path "$_\..\share\extension\vector.control") -and ((& "$_\pg_ctl.exe" --version) -match '18\.') } | Select-Object -First 1
if (!$bin) { throw 'Set GEO_MODEL_TEST_PG_BIN to PostgreSQL 18 bin with vector' }
$control = Join-Path $bin pg_ctl.exe
if ($Stop) { & $control stop -D $cluster -m fast -w; return }
New-Item -ItemType Directory -Path $state -Force | Out-Null
if (!(Test-Path "$cluster\PG_VERSION")) {
    $login = [Security.Principal.WindowsIdentity]::GetCurrent().Name.Split('\')[-1]
    if ($login -notmatch '^[A-Za-z0-9_.-]+$') { throw 'Unsupported SSPI name' }
    & "$bin\initdb.exe" -D $cluster -U geo_studio --auth-host=sspi --auth-local=reject -E UTF8 --no-locale *> $null
    if ($LASTEXITCODE) { throw 'initdb failed' }
    Set-Content -Encoding ascii -LiteralPath "$cluster\pg_ident.conf" -Value "studio $login geo_studio"
    Set-Content -Encoding ascii -LiteralPath "$cluster\pg_hba.conf" -Value 'host all geo_studio 127.0.0.1/32 sspi map=studio include_realm=0'
}
& $control status -D $cluster *> $null
if ($LASTEXITCODE) {
    $pg = Start-Process -FilePath $control -WindowStyle Hidden -PassThru -ArgumentList ('start -D "{0}" -l "{1}" -o "-h 127.0.0.1 -p 55631" -w -t 20' -f $cluster, "$state\postgres.log") -RedirectStandardOutput "$state\start.log" -RedirectStandardError "$state\error.log"
    if (!$pg.WaitForExit(25000) -or $pg.ExitCode) { throw "PostgreSQL startup failed. Check $state" }
}
$env:GEO_TEST_ADMIN_DATABASE_URL='postgresql+psycopg://geo_studio@127.0.0.1:55631/postgres'
$env:GEO_DATABASE_URL='postgresql+psycopg://geo_studio@127.0.0.1:55631/geo_offline'
$python = Join-Path $PSScriptRoot '..\.venv\Scripts\python.exe'
& $python -c "import psycopg; c=psycopg.connect('host=127.0.0.1 port=55631 user=geo_studio dbname=postgres',autocommit=True); print(c.info.server_version); c.execute('select 1 from pg_database where datname=%s', ('geo_offline',)).fetchone() or c.execute('create database geo_offline'); c.close()"
if ($LASTEXITCODE) { throw 'Database initialization failed' }
