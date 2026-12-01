$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
if (!$env:INTELLIOPS_PROXY_URL) { $env:INTELLIOPS_PROXY_URL = 'http://127.0.0.1:8000' }
Invoke-RestMethod ($env:INTELLIOPS_PROXY_URL + '/api/v1/health') -TimeoutSec 5 | Out-Null
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path (Get-Location) '.worktmp\playwright'
Push-Location frontend
try {
    node node_modules/@playwright/test/cli.js test
    $result = $LASTEXITCODE
} finally { Pop-Location }
exit $result
