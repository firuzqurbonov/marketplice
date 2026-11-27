$ErrorActionPreference = 'Stop'
$taskProjectRoot = Split-Path -Parent $PSScriptRoot
$taskBackendCompose = Join-Path $taskProjectRoot 'docker-compose.yml'
$taskFrontendCompose = Join-Path $PSScriptRoot 'docker-compose.yml'

docker compose -f $taskBackendCompose up -d
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

docker compose -f $taskBackendCompose -f $taskFrontendCompose up --build -d frontend
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host 'Frontend: http://localhost:3000'
Write-Host 'Swagger:  http://localhost:8001/swagger/'
