$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$backendRoot = Join-Path $projectRoot "backend"
$python = Join-Path $backendRoot ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $python)) {
    throw "Backend virtual environment not found. Create backend/.venv and install the backend dependencies first."
}

Set-Location -LiteralPath $backendRoot
& $python -m uvicorn marketing_agent.main:app --host 127.0.0.1 --port 8001
