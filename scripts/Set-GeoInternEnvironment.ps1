# Run interactively in the PowerShell session that will launch local GEO.
param([string]$Model)

$endpoint = 'https://discovery-api.intern-ai.org.cn/v1'
if ($Model -and $Model -cnotmatch '^[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}$') {
    throw 'Enter the exact approved model ID from the account catalogue.'
}
$secure = Read-Host 'Intern InkStone API key' -AsSecureString
$pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
    $credential = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer).Trim()
    if (-not $credential) { throw 'No credential entered.' }
    $env:GEO_INTERN_API_KEY = $credential
    $env:GEO_INTERN_BASE_URL = $endpoint
    if ($Model) { $env:GEO_INTERN_MODEL = $Model }
    else { Remove-Item Env:GEO_INTERN_MODEL -ErrorAction SilentlyContinue }
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
    Remove-Variable credential,secure,pointer -ErrorAction SilentlyContinue
}
Write-Host 'Credential loaded in this process. No network calls were made.'
