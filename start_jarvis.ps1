# J.A.R.V.I.S. / E.D.I.T.H. — Windows One-Click Setup & Launcher
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

Write-Host "=================================================" -ForegroundColor Cyan
Write-Host "  J.A.R.V.I.S. / E.D.I.T.H. Voice Agent Launcher " -ForegroundColor Cyan
Write-Host "=================================================" -ForegroundColor Cyan

# 1. Create .env from .env.example if missing
if (-not (Test-Path "$Root\.env")) {
    Copy-Item "$Root\.env.example" "$Root\.env"
    Write-Host "[+] Created .env from .env.example (optional: add GEMINI_API_KEY, OPENAI_API_KEY, or ANTHROPIC_API_KEY)." -ForegroundColor Yellow
}

# 2. Setup Python virtual environment
if (-not (Test-Path "$Root\.venv\Scripts\python.exe")) {
    Write-Host "[+] Creating Python virtual environment..." -ForegroundColor Cyan
    python -m venv "$Root\.venv"
}

Write-Host "[+] Installing/verifying Python dependencies..." -ForegroundColor Cyan
& "$Root\.venv\Scripts\pip.exe" install -q -r "$Root\backend\requirements.txt"

# 3. Build frontend if dist/ doesn't exist yet
if (-not (Test-Path "$Root\frontend\dist\index.html")) {
    Write-Host "[+] Building React holographic HUD..." -ForegroundColor Cyan
    Push-Location "$Root\frontend"
    npm install
    npm run build
    Pop-Location
}

# 4. Open browser and start FastAPI server
Write-Host "[+] Launching J.A.R.V.I.S. at http://127.0.0.1:8000 ..." -ForegroundColor Green
Start-Process "http://127.0.0.1:8000"

Push-Location "$Root\backend"
& "$Root\.venv\Scripts\python.exe" main.py
Pop-Location
