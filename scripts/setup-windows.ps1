# GREENVITA Windows setup helper
$ErrorActionPreference = "Stop"

function Require-Command([string]$Name, [string]$InstallHint) {
  if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
    throw "$Name is not installed or is not on PATH. $InstallHint"
  }
}

Write-Host "GREENVITA Enterprise Manager - Windows setup" -ForegroundColor Green
Write-Host "Checking required tools..."

Require-Command "git" "Install Git for Windows: https://git-scm.com/download/win"
Require-Command "node" "Install the Node.js LTS release: https://nodejs.org/"
Require-Command "npm" "Install Node.js LTS, which includes npm."
Require-Command "docker" "Install Docker Desktop: https://www.docker.com/products/docker-desktop/"

$nodeVersion = (node --version).Trim()
$npmVersion = (npm --version).Trim()
$gitVersion = (git --version).Trim()
Write-Host "Detected $gitVersion, Node $nodeVersion, npm $npmVersion"

$dockerInfo = docker info 2>&1
if ($LASTEXITCODE -ne 0) {
  throw "Docker Desktop is installed but not running. Open Docker Desktop, wait until it says Engine running, then run this script again."
}

if (-not (Test-Path ".env") -and (Test-Path ".env.example")) {
  Copy-Item ".env.example" ".env"
  Write-Host "Created local .env from .env.example."
}

if (-not (Test-Path ".env")) {
  throw "Missing .env file. Create it by copying .env.example to .env."
}

Write-Host "Starting PostgreSQL and the API containers..."
docker compose up --build -d
if ($LASTEXITCODE -ne 0) { throw "Docker Compose failed. Review the error above." }

Write-Host "Installing frontend dependencies..."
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
Write-Host "API docs: http://localhost:8000/docs"
Write-Host "Next run .\scripts\run-windows.ps1 to start the web app."
