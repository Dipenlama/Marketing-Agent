$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$backendRoot = Join-Path $projectRoot "backend"
$python = Join-Path $backendRoot ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $python)) {
    throw "Backend virtual environment not found. Create backend/.venv and install the backend dependencies first."
}

# Free port 8001 first. A leftover process keeps serving the old code and
# silently ignores the new one, which looks like "my changes did nothing".
$existing = Get-NetTCPConnection -LocalPort 8001 -State Listen -ErrorAction SilentlyContinue
foreach ($connection in $existing) {
    Write-Host "Stopping process $($connection.OwningProcess) already on port 8001..."
    Stop-Process -Id $connection.OwningProcess -Force -ErrorAction SilentlyContinue
}
if ($existing) { Start-Sleep -Seconds 1 }

Set-Location -LiteralPath $backendRoot
Write-Host "Backend starting on http://127.0.0.1:8001"
& $python -m uvicorn marketing_agent.main:app --host 127.0.0.1 --port 8001 --reload
