# Start GREENVITA Enterprise Manager web interface
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$NodeInstall = "C:\Program Files\nodejs"
if (-not (Get-Command "npm" -ErrorAction SilentlyContinue) -and (Test-Path "$NodeInstall\npm.cmd")) {
  $env:Path += ";$NodeInstall"
}

if (-not (Test-Path ".env")) {
  throw "Missing .env. Run .\scripts\setup-windows.ps1 first."
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
  throw "Node.js/npm is missing. Install Node.js LTS and reopen PowerShell."
}
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
  throw "Docker is missing. Install Docker Desktop."
}

docker compose up -d
if ($LASTEXITCODE -ne 0) {
  throw "Could not start backend services. Open Docker Desktop and inspect: docker compose logs"
}

Push-Location "apps/web"
try {
  if (-not (Test-Path "node_modules")) {
    npm install
    if ($LASTEXITCODE -ne 0) { throw "npm install failed." }
  }
  npm run dev
} finally {
  Pop-Location
}
