#Requires -Version 7.0
param([switch]$CheckOnly)

$ErrorActionPreference = 'Stop'
$endpoint = 'https://discovery-api.intern-ai.org.cn/v1/chat/completions'
$model = 'deepseek-v4.1-flash-1214'
$outputRoot = 'D:\gpt\outputs\GEO-MODEL-001-B-R2'
$state = Join-Path $env:LOCALAPPDATA 'UniversalGEO\GEO-MODEL-001-B\R2'
$tests = @(
    @{
        name = 'chinese'; max = 128; json = $false
        prompt = '本次是虚构的连接测试。请仅回复：GEO模型连接成功。'
    }
    @{
        name = 'strict-json'; max = 256; json = $true
        prompt = '只输出严格 JSON 对象，键只能是 status 和 count，status 必须是字符串“连接成功”，count 必须是整数 2。不要输出 Markdown。'
    }
    @{
        name = 'synthetic-summary'; max = 768; json = $true
        prompt = @'
以下为虚构文章：青岑工坊北溪门店提供木刻体验课。每场120分钟，每人140元；只接受年满16周岁的参与者。未满18周岁者须由监护人现场签署安全须知。开课至少24小时前取消可全额退款。课程不包含进阶套色指导。

只输出严格 JSON 对象，包含以下键：location（门店字符串）、minutes（时长整数）、fee（元，整数）、min_age（最低年龄整数）、guardian_under（必须由监护人现场签字的年龄上界整数）、refund_hours（全额退款所需提前小时数，整数）、advanced_coloring（是否包含进阶套色指导，布尔值）和 summary（自行组织的一至两句中文摘要，保留全部上述事实、数值、单位、条件及否定，不增加新事实）。
'@
    }
)

function Read-StrictObject([string]$Body, [string[]]$Keys) {
    $document = [System.Text.Json.JsonDocument]::Parse($Body)
    try {
        if ($document.RootElement.ValueKind -ne [System.Text.Json.JsonValueKind]::Object) {
            throw 'EXPECTED_JSON_OBJECT'
        }
        $names = @($document.RootElement.EnumerateObject() | ForEach-Object Name)
        if ($names.Count -ne $Keys.Count -or @($Keys | Where-Object {
            $key = $_
            @($names | Where-Object { $_ -ceq $key }).Count -ne 1
        }).Count) { throw 'UNEXPECTED_OR_DUPLICATE_JSON_KEYS' }
        ConvertFrom-Json -InputObject $Body -AsHashtable
    } finally { $document.Dispose() }
}

function Test-Integer($Actual, [long]$Expected) {
    ($Actual -is [long] -or $Actual -is [int]) -and $Actual -eq $Expected
}

function Get-ResultStatus([string]$Name, [string]$Body) {
    try {
        switch ($Name) {
            'chinese' {
                if ($Body.Trim().TrimEnd('。') -ceq 'GEO模型连接成功') { return 'PASS' }
                return 'UNEXPECTED_TEXT'
            }
            'strict-json' {
                $data = Read-StrictObject $Body @('status', 'count')
                if ($data.status -ceq '连接成功' -and (Test-Integer $data.count 2)) {
                    return 'PASS'
                }
                return 'UNEXPECTED_JSON_VALUES'
            }
            'synthetic-summary' {
                $data = Read-StrictObject $Body @('location','minutes','fee','min_age',
                    'guardian_under','refund_hours','advanced_coloring','summary')
                if ($data.location -cne '青岑工坊北溪门店' -or
                    -not (Test-Integer $data.minutes 120) -or -not (Test-Integer $data.fee 140) -or
                    -not (Test-Integer $data.min_age 16) -or -not (Test-Integer $data.guardian_under 18) -or
                    -not (Test-Integer $data.refund_hours 24) -or
                    $data.advanced_coloring -isnot [bool] -or $data.advanced_coloring -or
                    $data.summary -isnot [string] -or [string]::IsNullOrWhiteSpace($data.summary)) {
                    return 'UNEXPECTED_JSON_VALUES'
                }
                return 'STRUCTURED_FACTS_MATCH_SUMMARY_REVIEW_REQUIRED'
            }
        }
    } catch { return 'INVALID_STRICT_JSON' }
    throw 'UNKNOWN_TEST'
}

function Write-NewJson([string]$Path, $Value) {
    $bytes = [Text.Encoding]::UTF8.GetBytes(($Value | ConvertTo-Json -Depth 10))
    $file = [IO.File]::Open($Path, 'CreateNew', 'Write', 'Read')
    try {
        $file.Write($bytes, 0, $bytes.Length)
        $file.Flush($true)
    } finally { $file.Dispose() }
}

if ($CheckOnly) {
    if ((Get-ResultStatus 'chinese' 'GEO模型连接成功。') -cne 'PASS' -or
        (Get-ResultStatus 'strict-json' '{"status":"连接成功","count":2}') -cne 'PASS' -or
        (Get-ResultStatus 'strict-json' '{"status":"连接成功","count":2,"count":2}') -cne 'INVALID_STRICT_JSON' -or
        (Get-ResultStatus 'strict-json' '{"status":"连接成功","count":"2"}') -cne 'UNEXPECTED_JSON_VALUES' -or
        (Get-ResultStatus 'synthetic-summary' '{"location":"青岑工坊北溪门店","minutes":120,"fee":140,"min_age":16,"guardian_under":18,"refund_hours":24,"advanced_coloring":false,"summary":"此处只验证结构。"}') -cne 'STRUCTURED_FACTS_MATCH_SUMMARY_REVIEW_REQUIRED') {
        throw 'LOCAL_VALIDATION_FAILED'
    }
    Write-Output 'LOCAL_VALIDATION_PASS; HTTP requests: 0'
    return
}

$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$mutex = [Threading.Mutex]::new($false, "Global\UniversalGEO-Model001B-$sid")
$locked = $false
$secure = $null
$credential = $null
$runPath = Join-Path $state 'run.json'
try {
    try { $locked = $mutex.WaitOne(0) } catch [Threading.AbandonedMutexException] { $locked = $true }
    if (-not $locked) { throw '已有 GEO 模型测试在运行。' }
    if (Test-Path -LiteralPath $runPath) {
        throw "R2 已启动过。请查看本轮回执，脚本不会重置次数：$outputRoot"
    }
    New-Item -ItemType Directory -Force -Path $state, $outputRoot | Out-Null
    if (@(Get-ChildItem -LiteralPath $outputRoot -Filter 'attempt-*.json').Count) {
        throw '已存在 R2 请求记录，请先核对历史用量。'
    }
    Write-Host "仅调用 $model，最多 3 次，无自动重试。"
    Write-Host '请在端砚控制台为本次专用新密钥设置 100 墨点上限。输入 CAP100 确认。'
    if ((Read-Host '确认专用密钥已设置额度上限') -cne 'CAP100') {
        Write-Output 'CANCELLED; HTTP requests: 0'
        return
    }
    $secure = Read-Host '输入新的端砚测试 API Key（隐藏）' -AsSecureString
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { $credential = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr).Trim() }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
    if ([string]::IsNullOrWhiteSpace($credential) -or $credential -match '[^\x21-\x7e]') {
        throw '密钥为空或含非法字符。'
    }
    Write-NewJson $runPath @{
        started_at = [DateTimeOffset]::UtcNow.ToString('o')
        model = $model; attempt_limit = 3; key_cap_confirmed_by_operator = 100
    }
    $receipts = @()
    for ($i = 0; $i -lt $tests.Count; $i++) {
        $case = $tests[$i]
        $number = $i + 1
        $attemptPath = Join-Path $outputRoot "attempt-$number.json"
        Write-NewJson $attemptPath @{
            number = $number; test = $case.name; status = 'DISPATCH_RESERVED'
            started_at = [DateTimeOffset]::UtcNow.ToString('o')
        }
        $receipt = [ordered]@{
            number = $number; test = $case.name; requested_model = $model
            status = 'TRANSPORT_STATE_UNKNOWN'; console_ink_points = $null
            started_at = [DateTimeOffset]::UtcNow.ToString('o')
        }
        $payload = @{
            model = $model; messages = @(@{ role = 'user'; content = $case.prompt })
            max_tokens = $case.max; temperature = 0; stream = $false
        }
        if ($case.json) { $payload.response_format = @{ type = 'json_object' } }
        $handler = [Net.Http.HttpClientHandler]::new()
        $handler.AllowAutoRedirect = $false
        $handler.UseProxy = $false
        $client = [Net.Http.HttpClient]::new($handler)
        $client.Timeout = [TimeSpan]::FromSeconds(90)
        $req = [Net.Http.HttpRequestMessage]::new([Net.Http.HttpMethod]::Post, $endpoint)
        $response = $null
        $timer = [Diagnostics.Stopwatch]::StartNew()
        try {
            $req.Headers.Authorization = [Net.Http.Headers.AuthenticationHeaderValue]::new('Bearer', $credential)
            $req.Headers.ConnectionClose = $true
            $req.Content = [Net.Http.StringContent]::new(($payload | ConvertTo-Json -Depth 5 -Compress), [Text.Encoding]::UTF8, 'application/json')
            $response = $client.SendAsync($req).GetAwaiter().GetResult()
            $receipt.http_status = [int]$response.StatusCode
            if (-not $response.IsSuccessStatusCode) {
                $receipt.status = 'HTTP_ERROR'
                try {
                    $problem = $response.Content.ReadAsStringAsync().GetAwaiter().GetResult() | ConvertFrom-Json -AsHashtable
                    if ([string]$problem.error.code -cmatch '^[a-zA-Z0-9_.-]{1,64}$' -and
                        -not ([string]$problem.error.code).Contains($credential)) {
                        $receipt.provider_error_code = $problem.error.code
                    }
                } catch { }
            } else {
                $result = $response.Content.ReadAsStringAsync().GetAwaiter().GetResult() | ConvertFrom-Json -AsHashtable
                $choice = $result.choices[0]
                $receipt.returned_model = ([string]$result.model).Replace($credential, '[REDACTED]')
                $receipt.provider_response_id = ([string]$result.id).Replace($credential, '[REDACTED]')
                if ($response.Headers.Contains('x-request-id')) {
                    $receipt.provider_request_id = ([string](@($response.Headers.GetValues('x-request-id'))[0])).Replace($credential, '[REDACTED]')
                }
                $receipt.body = ([string]$choice.message.content).Replace($credential, '[REDACTED]')
                $receipt.finish_reason = ([string]$choice.finish_reason).Replace($credential, '[REDACTED]')
                $receipt.input_tokens = $result.usage.prompt_tokens
                $receipt.output_tokens = $result.usage.completion_tokens
                $receipt.reasoning_tokens = $result.usage.completion_tokens_details.reasoning_tokens ?? $result.usage.reasoning_tokens
                if ($receipt.returned_model -cne $model) { $receipt.status = 'UNEXPECTED_MODEL' }
                elseif ($null -eq $receipt.input_tokens -or $null -eq $receipt.output_tokens -or
                    -not (Test-Integer $receipt.input_tokens ([long]$receipt.input_tokens)) -or
                    -not (Test-Integer $receipt.output_tokens ([long]$receipt.output_tokens)) -or
                    $receipt.input_tokens -lt 0 -or $receipt.output_tokens -lt 0 -or
                    ($null -ne $receipt.reasoning_tokens -and
                    (-not (Test-Integer $receipt.reasoning_tokens ([long]$receipt.reasoning_tokens)) -or
                    $receipt.reasoning_tokens -lt 0 -or $receipt.reasoning_tokens -gt $receipt.output_tokens))) {
                    $receipt.status = 'USAGE_UNVERIFIED'
                    foreach ($field in @('input_tokens','output_tokens','reasoning_tokens')) {
                        if ($receipt[$field] -isnot [ValueType]) { $receipt[$field] = $null }
                    }
                } else {
                    $receipt.estimated_ink_points = ([decimal]$receipt.input_tokens * 1000 + [decimal]$receipt.output_tokens * 4000) / 1000000
                    $receipt.status = if ($receipt.finish_reason -ceq 'stop') {
                        Get-ResultStatus $case.name $receipt.body
                    } else { 'INCOMPLETE_RESPONSE' }
                }
            }
        } catch {
            $receipt.error_type = $_.Exception.GetType().Name
            if ($receipt.http_status -ge 200 -and $receipt.http_status -lt 300) { $receipt.status = 'INVALID_RESPONSE' }
        } finally {
            foreach ($field in @('input_tokens','output_tokens','reasoning_tokens')) {
                if ($receipt[$field] -isnot [ValueType]) { $receipt[$field] = $null }
            }
            $receipt.elapsed_ms = $timer.ElapsedMilliseconds
            if ($response) { $response.Dispose() }
            $req.Dispose()
            $client.Dispose()
        }
        Write-NewJson (Join-Path $outputRoot "receipt-$number.json") $receipt
        $receipts += $receipt
        $receipt | ConvertTo-Json -Depth 6 | Write-Output
        if ($receipt.status -in @('TRANSPORT_STATE_UNKNOWN','HTTP_ERROR','INVALID_RESPONSE','UNEXPECTED_MODEL','USAGE_UNVERIFIED') -or
            ($number -eq 1 -and $receipt.status -cne 'PASS')) { break }
    }
    $charges = @()
    foreach ($receipt in $receipts) {
        $rawCharge = Read-Host "从控制台核对请求 $($receipt.number) 的实际墨点后输入数值，直接回车则保留待对账"
        $amount = [decimal]0
        $verified = [decimal]::TryParse($rawCharge, [Globalization.NumberStyles]::AllowDecimalPoint,
            [Globalization.CultureInfo]::InvariantCulture, [ref]$amount) -and $amount -ge 0 -and $amount -le 100
        $charges += @{
            number = $receipt.number
            provider_response_id = $receipt.provider_response_id
            status = if ($verified) { 'OPERATOR_RECONCILED' } else { 'PENDING_CONSOLE_RECONCILIATION' }
            actual_ink_points = if ($verified) { $amount } else { $null }
        }
    }
    Write-NewJson (Join-Path $outputRoot 'reconciliation.json') @{ charges = $charges }
    Write-Output "回执目录：$outputRoot"
} finally {
    $credential = $null
    if ($secure) { $secure.Dispose() }
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
