$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$settings = ConvertFrom-StringData (Get-Content .env -Raw)
$env:DATABASE_URL = 'postgresql+psycopg://intelliops:' + $settings.POSTGRES_PASSWORD + '@127.0.0.1:5432/intelliops'
$env:JWT_SECRET = $settings.JWT_SECRET
$env:REDIS_URL = 'redis://127.0.0.1:6379/0'
foreach ($name in @('GROQ_API_KEY', 'GROQ_FAST_MODEL', 'GROQ_STRONG_MODEL')) {
    if ($settings.ContainsKey($name) -and -not [Environment]::GetEnvironmentVariable($name)) {
        [Environment]::SetEnvironmentVariable($name, $settings[$name])
    }
}
$python = '.\.venv\Scripts\python.exe'
& $python -m alembic upgrade head
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$port = if ($env:INTELLIOPS_API_PORT) { $env:INTELLIOPS_API_PORT } else { '8000' }
& $python -m uvicorn backend.main:app --host 127.0.0.1 --port $port --no-access-log
exit $LASTEXITCODE
