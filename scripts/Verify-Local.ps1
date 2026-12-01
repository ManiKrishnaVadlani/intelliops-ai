$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$settings = ConvertFrom-StringData (Get-Content .env -Raw)
$env:DATABASE_URL = 'postgresql+psycopg://intelliops:' + $settings.POSTGRES_PASSWORD + '@127.0.0.1:5432/intelliops'
$env:JWT_SECRET = $settings.JWT_SECRET
$env:REDIS_URL = 'redis://127.0.0.1:6379/0'
$env:INTELLIOPS_INTEGRATION = '1'
$python = '.\.venv\Scripts\python.exe'
& $python -m alembic upgrade head
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $python -m pytest -q
exit $LASTEXITCODE
