# GREENVITA presentation launcher (Windows PowerShell)
# Safe: uses the presentation branch's local .env and Docker volume.
# Does not deploy, migrate production, delete data, or modify Git branches.

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

function Require-Command([string]$Name, [string]$Hint) {
  if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
    throw "$Name is required. $Hint"
  }
}

$NodeInstall = "C:\Program Files\nodejs"
if (-not (Get-Command node -ErrorAction SilentlyContinue) -and (Test-Path "$NodeInstall\node.exe")) {
  $env:Path += ";$NodeInstall"
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue) -and (Test-Path "$NodeInstall\npm.cmd")) {
  $env:Path += ";$NodeInstall"
}

Require-Command "git" "Install Git for Windows."
Require-Command "node" "Install Node.js LTS."
Require-Command "npm" "Install Node.js LTS."
Require-Command "docker" "Install Docker Desktop and start its Linux engine."

if (-not (Test-Path ".env")) {
  if (Test-Path ".env.example") {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example. Review AI settings if you want live AI." -ForegroundColor Yellow
  } else {
    throw "No .env or .env.example found."
  }
}

docker info *> $null
if ($LASTEXITCODE -ne 0) {
  throw "Docker Desktop engine is not running. Start Docker Desktop and run this script again."
}

Write-Host "Starting local PostgreSQL and API..." -ForegroundColor Cyan
docker compose up -d --build
if ($LASTEXITCODE -ne 0) { throw "Backend startup failed. Check: docker compose logs --tail=100" }

Write-Host "Waiting for API health..." -ForegroundColor Cyan
$healthy = $false
for ($i = 0; $i -lt 40; $i++) {
  try {
    $health = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/health" -TimeoutSec 3
    if ($health.status -eq "ok") { $healthy = $true; break }
  } catch {}
  Start-Sleep -Seconds 3
}
if (-not $healthy) {
  docker compose logs --tail=80 api
  throw "API did not become healthy. Review the logs above."
}

Write-Host "Preparing synthetic presentation records (only if the local database is empty)..." -ForegroundColor Cyan
docker compose exec -T api python scripts/seed_presentation.py
if ($LASTEXITCODE -ne 0) { throw "Presentation data preparation failed. Existing data has not been deleted." }

Write-Host "Checking frontend production build..." -ForegroundColor Cyan
Push-Location "apps/web"
try {
  if (-not (Test-Path "node_modules")) {
    npm install
    if ($LASTEXITCODE -ne 0) { throw "npm install failed." }
  }
  npm run build
  if ($LASTEXITCODE -ne 0) { throw "Frontend build failed." }

  Write-Host "Starting presentation web server in a new PowerShell window..." -ForegroundColor Cyan
  $npmCmd = (Get-Command npm).Source
  Start-Process powershell.exe -ArgumentList @(
    "-NoExit",
    "-Command",
    "Set-Location '$((Get-Location).Path)'; npm run dev"
  )
} finally {
  Pop-Location
}

Start-Sleep -Seconds 4
Start-Process "http://localhost:5173"
Write-Host ""
Write-Host "GREENVITA local presentation is starting." -ForegroundColor Green
Write-Host "Web app: http://localhost:5173"
Write-Host "API docs: http://localhost:8000/docs"
Write-Host "Health: http://localhost:8000/api/v1/health"
Write-Host "Stop backend when finished: docker compose down"
Write-Host "Do NOT use 'docker compose down -v' unless you intend to erase local demo data."
