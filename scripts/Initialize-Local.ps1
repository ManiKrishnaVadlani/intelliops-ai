$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
if (!(Test-Path .env)) {
    $password = [guid]::NewGuid().ToString('N')
    $jwt = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
    [IO.File]::WriteAllLines((Join-Path (Get-Location) '.env'),
        @("POSTGRES_PASSWORD=$password", "JWT_SECRET=$jwt"))
}
docker compose up -d --wait postgres redis
exit $LASTEXITCODE
