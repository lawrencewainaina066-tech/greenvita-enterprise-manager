# GREENVITA Windows setup helper
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

# Repair the common Windows PATH issue for the current PowerShell session.
$NodeInstall = "C:\Program Files\nodejs"
if (-not (Get-Command "node" -ErrorAction SilentlyContinue) -and (Test-Path "$NodeInstall\node.exe")) {
  $env:Path += ";$NodeInstall"
}

function Require-Command([string]$Name, [string]$InstallHint) {
  if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
    throw "$Name is not installed or is not on PATH. $InstallHint"
  }
}

Write-Host "GREENVITA Enterprise Manager - Windows setup" -ForegroundColor Green
Write-Host "Repository: $RepoRoot"
Write-Host "Checking required tools..."

Require-Command "git" "Install Git for Windows: https://git-scm.com/download/win"
Require-Command "node" "Install Node.js LTS: https://nodejs.org/"
Require-Command "npm" "Install Node.js LTS, which includes npm."
Require-Command "docker" "Install Docker Desktop: https://www.docker.com/products/docker-desktop/"

$nodeVersion = (node --version).Trim()
$npmVersion = (npm --version).Trim()
$gitVersion = (git --version).Trim()
Write-Host "Detected $gitVersion, Node $nodeVersion, npm $npmVersion"

docker compose version | Out-Host
if ($LASTEXITCODE -ne 0) { throw "Docker Compose is unavailable. Update or reinstall Docker Desktop." }

$dockerInfo = docker info 2>&1
if ($LASTEXITCODE -ne 0) {
  throw "Docker Desktop is installed but its engine is not running. Open Docker Desktop, wait for Engine running, then retry."
}

if (-not (Test-Path ".env") -and (Test-Path ".env.example")) {
  Copy-Item ".env.example" ".env"
  Write-Host "Created local .env from .env.example."
}
if (-not (Test-Path ".env")) { throw "Missing .env file and .env.example." }

Write-Host "Starting PostgreSQL and the API containers..."
docker compose up --build -d
if ($LASTEXITCODE -ne 0) { throw "Docker Compose failed. Review the error above." }

Write-Host "Installing frontend dependencies and checking production build..."
Push-Location "apps/web"
try {
  npm install
  if ($LASTEXITCODE -ne 0) { throw "npm install failed." }
  npm run build
  if ($LASTEXITCODE -ne 0) { throw "Frontend production build failed. Review the TypeScript/build errors above." }
} finally {
  Pop-Location
}

Write-Host ""
Write-Host "Setup completed." -ForegroundColor Green
Write-Host "Web app: http://localhost:5173 (run .\scripts\run-windows.ps1)"
Write-Host "API docs: http://localhost:8000/docs"
