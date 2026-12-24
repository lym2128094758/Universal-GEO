#Requires -Version 7.0
function Invoke-GeoModelSession {
    param(
        [Parameter(Mandatory)][scriptblock]$Work,
        [switch]$Live,
        [switch]$SaveCredential,
        [string]$BgeModel
    )
    $repo = Split-Path -Parent $PSScriptRoot
    $python = Join-Path $repo '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw '未找到项目虚拟环境。' }
    $state = Join-Path $env:LOCALAPPDATA 'UniversalGEO\GEO-MODEL-002'
    $cluster = Join-Path $state 'pg'
    $keys = @('GEO_TEST_ADMIN_DATABASE_URL', 'GEO_INTERN_API_KEY', 'GEO_INTERN_BASE_URL',
              'GEO_INTERN_MODEL', 'PYTHONUTF8', 'PYTHONUNBUFFERED')
    $saved = @{}
    foreach ($name in $keys) { $saved[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
    $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    $mutex = [Threading.Mutex]::new($false, "Global\UniversalGEO-Model002-$sid")
    $held = $false
    $started = $false
    $secretPath = Join-Path $state 'inkstone.dpapi'
    try {
        try { $held = $mutex.WaitOne(0) }
        catch [Threading.AbandonedMutexException] { $held = $true }
        if (-not $held) { throw '本机已有 GEO-MODEL-002 进程。' }

        Remove-Item -LiteralPath 'Env:GEO_INTERN_API_KEY' -ErrorAction SilentlyContinue
        $env:PYTHONUTF8 = '1'
        $env:PYTHONUNBUFFERED = '1'
        $env:GEO_TEST_ADMIN_DATABASE_URL = 'postgresql+psycopg://geo_model002_local@127.0.0.1:55602/postgres'
        $env:GEO_INTERN_BASE_URL = 'https://discovery-api.intern-ai.org.cn/v1'
        $env:GEO_INTERN_MODEL = 'deepseek-v4.1-flash-1214'
        Write-Host '[环境] 检查项目依赖'
        $imports = 'import sqlalchemy, psycopg, alembic, geo, httpx'
        if ($BgeModel) {
            $imports += ', onnxruntime, tokenizers'
            foreach ($file in 'model_quantized.onnx','tokenizer.json') {
                if (-not (Test-Path -LiteralPath (Join-Path $BgeModel $file) -PathType Leaf)) {
                    throw "BGE-M3 缺少文件 $file"
                }
            }
        }
        & $python -c $imports
        if ($LASTEXITCODE) { throw '项目依赖缺失，请检查 uv.lock 和虚拟环境。' }
        if ($Live) {
            $credential = $saved['GEO_INTERN_API_KEY']
            if (-not $credential) {
                $secret = if (Test-Path -LiteralPath $secretPath -PathType Leaf) {
                    try { ConvertTo-SecureString -String (Get-Content -Raw -LiteralPath $secretPath).Trim() -ErrorAction Stop }
                    catch { throw '当前用户无法解密本地端砚配置。' }
                } else { Read-Host '请输入端砚 API Key（隐藏）' -AsSecureString }
                try {
                    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
                    try { $credential = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer).Trim() }
                    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer) }
                } finally { $secret.Dispose() }
            }
            if ($credential -notmatch '^[\x21-\x7e]+$') { throw '端砚密钥为空或包含无效字符。' }
        }
        $locations = @($env:GEO_MODEL_TEST_PG_BIN)
        $installed = Get-Command pg_ctl.exe -ErrorAction SilentlyContinue
        if ($installed) { $locations += Split-Path -Parent $installed.Source }
        $locations += @(Get-ChildItem -LiteralPath $env:TEMP -Directory -Filter 'geo-wp03-*' |
            ForEach-Object { Join-Path $_.FullName 'bin' })
        $locations += Join-Path $env:ProgramFiles 'PostgreSQL\18\bin'
        $bin = $locations | Where-Object {
            $_ -and (Test-Path -LiteralPath (Join-Path $_ 'pg_ctl.exe')) -and
            ((& (Join-Path $_ 'pg_ctl.exe') --version) -match 'PostgreSQL\) 18\.')
        } | Select-Object -First 1
        if (-not $bin) { throw '未找到 PostgreSQL 18 程序。' }
        $control = Join-Path $bin 'pg_ctl.exe'
        New-Item -ItemType Directory -Force -Path $state | Out-Null
        if (-not (Test-Path -LiteralPath (Join-Path $cluster 'PG_VERSION'))) {
            $login = [Security.Principal.WindowsIdentity]::GetCurrent().Name.Split('\')[-1]
            if ($login -notmatch '^[A-Za-z0-9_.-]+$') { throw '无法映射 Windows 当前账号。' }
            & (Join-Path $bin 'initdb.exe') -D $cluster -U geo_model002_local --auth-host=sspi --auth-local=reject -E UTF8 --no-locale *> $null
            if ($LASTEXITCODE) { throw '隔离数据库初始化失败。' }
            Set-Content -Encoding ascii -LiteralPath (Join-Path $cluster 'pg_ident.conf') -Value "geo_model002 $login geo_model002_local"
            Set-Content -Encoding ascii -LiteralPath (Join-Path $cluster 'pg_hba.conf') -Value 'host all geo_model002_local 127.0.0.1/32 sspi map=geo_model002 include_realm=0'
        }
        & $control status -D $cluster *> $null
        if ($LASTEXITCODE -ne 0) {
            $start = @{
                FilePath = $control
                WindowStyle = 'Hidden'
                PassThru = $true
                ArgumentList = ('start -D "{0}" -l "{1}" -o "-h 127.0.0.1 -p 55602" -w -t 15' -f $cluster, (Join-Path $state 'postgres.log'))
                RedirectStandardOutput = Join-Path $state 'pg-start.log'
                RedirectStandardError = Join-Path $state 'pg-start-error.log'
            }
            $worker = Start-Process @start
            if (-not $worker.WaitForExit(20000) -or $worker.ExitCode) { throw '隔离 PostgreSQL 启动失败。' }
            $started = $true
            Write-Host "[数据库] 已启动隔离 PostgreSQL :55602"
        }

        Push-Location -LiteralPath $repo
        try {
            & $python -c 'import psycopg; c=psycopg.connect("host=127.0.0.1 port=55602 user=geo_model002_local dbname=postgres connect_timeout=5"); assert c.info.server_version // 10000 == 18; assert c.execute("select 1 from pg_available_extensions where name = %s", ("vector",)).fetchone(); c.close()'
            if ($LASTEXITCODE) { throw '隔离 PostgreSQL 或 pgvector 预检失败。' }
            Write-Host '[数据库] PostgreSQL 18 / pgvector 已就绪'
            if ($Live) {
                if ($SaveCredential) {
                    $secure = ConvertTo-SecureString -String $credential -AsPlainText -Force
                    try {
                        $temp = Join-Path $state ([IO.Path]::GetRandomFileName())
                        try {
                            ConvertFrom-SecureString $secure | Set-Content -Encoding ascii -LiteralPath $temp
                            [IO.File]::Move($temp, $secretPath, $true)
                        } finally {
                            if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp }
                        }
                    } finally { $secure.Dispose() }
                }
                $env:GEO_INTERN_API_KEY = $credential
                $credential = $null
                Write-Host '[端砚] 将用首笔未执行的真实实验请求验证模型连接'
            }
            & $Work $python
        } finally { Pop-Location }
    } finally {
        $credential = $null
        try {
            foreach ($name in $keys) {
                if ($null -eq $saved[$name]) {
                    Remove-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue
                } else {
                    [Environment]::SetEnvironmentVariable($name, $saved[$name], 'Process')
                }
            }
            $saved.Clear()
            if ($started) {
                & $control stop -D $cluster -m fast -w -t 15 *> $null
                if ($LASTEXITCODE) { Write-Warning '本轮 PostgreSQL 未正常停止。' }
            }
        } finally {
            if ($held) { $mutex.ReleaseMutex() }
            $mutex.Dispose()
        }
    }
}
