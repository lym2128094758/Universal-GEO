#Requires -Version 7.0
param(
    [switch]$PrepareOnly,
    [switch]$ReportOnly,
    [switch]$RunOnly,
    [string]$OutputRoot = 'D:\gpt\outputs\GEO-MODEL-002-R1'
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repo '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw '未找到项目虚拟环境。' }
$state = Join-Path $env:LOCALAPPDATA 'UniversalGEO\GEO-MODEL-002'
$cluster = Join-Path $state 'pg'
$keys = @('GEO_TEST_ADMIN_DATABASE_URL', 'GEO_INTERN_API_KEY', 'GEO_INTERN_BASE_URL',
          'GEO_INTERN_MODEL', 'PYTHONUTF8')
$saved = @{}
foreach ($name in $keys) { $saved[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$mutex = [Threading.Mutex]::new($false, "Global\UniversalGEO-Model002-$sid")
$held = $false
$started = $false
try {
    try { $held = $mutex.WaitOne(0) }
    catch [Threading.AbandonedMutexException] { $held = $true }
    if (-not $held) { throw '本机已有 GEO-MODEL-002 进程。' }
    [Environment]::SetEnvironmentVariable('GEO_INTERN_API_KEY', $null, 'Process')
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
    }
    Push-Location -LiteralPath $repo
    try {
        $env:PYTHONUTF8 = '1'
        $env:GEO_TEST_ADMIN_DATABASE_URL = 'postgresql+psycopg://geo_model002_local@127.0.0.1:55602/postgres'
        & $python -m scripts.geo_model002_r1_corpus (Join-Path $OutputRoot '08_Pilot002新增实验')
        if ($LASTEXITCODE) { throw '冻结文章集核验失败。' }
        if ($PrepareOnly -and $ReportOnly) { throw '只能选择一种离线模式。' }
        if ($PrepareOnly) {
            & $python -m scripts.geo_model002_r1_run $OutputRoot
            if ($LASTEXITCODE) { throw '实库预检中断。' }
            return
        }
        $runExit = 0
        if (-not $ReportOnly) {
            $env:GEO_INTERN_API_KEY = $saved['GEO_INTERN_API_KEY']
            if (-not $env:GEO_INTERN_API_KEY) {
                $secret = Read-Host '请输入端砚 API Key（隐藏）' -AsSecureString
                $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
                try { $env:GEO_INTERN_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer).Trim() }
                finally {
                    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
                    $secret.Dispose()
                }
            }
            if ($env:GEO_INTERN_API_KEY -notmatch '^[\x21-\x7e]+$') { throw '密钥为空或包含无效字符。' }
            $env:GEO_INTERN_BASE_URL = 'https://discovery-api.intern-ai.org.cn/v1'
            $env:GEO_INTERN_MODEL = 'deepseek-v4.1-flash-1214'
            & $python -m scripts.geo_model002_r1_run $OutputRoot --live
            $runExit = $LASTEXITCODE
        }
        [Environment]::SetEnvironmentVariable('GEO_INTERN_API_KEY', $null, 'Process')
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
    } finally { Pop-Location }
} finally {
    foreach ($name in $keys) {
        [Environment]::SetEnvironmentVariable($name, $saved[$name], 'Process')
    }
    $saved.Clear()
    if ($started) { & $control stop -D $cluster -m fast -w -t 15 *> $null }
    if ($held) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
