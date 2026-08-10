$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$backendRoot = Join-Path $projectRoot "backend"
$frontendRoot = Join-Path $projectRoot "frontend"
$python = Join-Path $backendRoot ".venv\Scripts\python.exe"
$frontendPackage = Join-Path $frontendRoot "package.json"

if (-not (Test-Path -LiteralPath $python)) {
    throw "Backend virtual environment not found. Create backend/.venv and install the backend dependencies first."
}

if (-not (Test-Path -LiteralPath $frontendPackage)) {
    throw "Frontend package.json was not found."
}

if (-not (Test-Path -LiteralPath (Join-Path $frontendRoot "node_modules"))) {
    throw "Frontend dependencies are not installed. Run: npm --prefix frontend install"
}

Write-Host "Starting Intelligent Marketing Agent..." -ForegroundColor Cyan
Write-Host "Backend:  http://127.0.0.1:8001" -ForegroundColor DarkCyan
Write-Host "Frontend: http://localhost:5173" -ForegroundColor DarkCyan
Write-Host "Press Ctrl+C to stop services started by this command.`n" -ForegroundColor DarkGray

function Test-PortInUse([int]$Port) {
    return $null -ne (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1)
}

function Test-Backend {
    try {
        $health = Invoke-RestMethod "http://127.0.0.1:8001/health" -TimeoutSec 2
        return $health.status -eq "ok"
    }
    catch {
        return $false
    }
}

function Test-Frontend {
    foreach ($url in @("http://127.0.0.1:5173", "http://localhost:5173")) {
        try {
            $response = Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 2
            $isReactRoot = $response.Content -match '<div\s+id=["'']root["''][^>]*>'
            $isProjectEntry = $response.Content -match '/src/main\.tsx'
            if ($response.StatusCode -eq 200 -and $isReactRoot -and $isProjectEntry) {
                return $true
            }
        }
        catch {
            # Try the next loopback binding.
        }
    }
    return $false
}

$backend = $null
$startedBackend = $false
$frontendAlreadyRunning = Test-Frontend

if (Test-Backend) {
    Write-Host "Backend is already running; reusing it." -ForegroundColor Yellow
}
elseif (Test-PortInUse 8001) {
    throw "Port 8001 is occupied by another application. Stop that process and run npm start again."
}
else {
    $backend = Start-Process `
        -FilePath $python `
        -ArgumentList "-m", "uvicorn", "marketing_agent.main:app", "--host", "127.0.0.1", "--port", "8001" `
        -WorkingDirectory $backendRoot `
        -NoNewWindow `
        -PassThru
    $startedBackend = $true
}

try {
    if ($startedBackend) {
        Start-Sleep -Milliseconds 900
    }
    if ($startedBackend -and $backend.HasExited) {
        throw "Backend could not start. Check whether port 8001 is already in use."
    }

    if ($frontendAlreadyRunning) {
        Write-Host "Frontend is already running; reusing it." -ForegroundColor Yellow
        if ($startedBackend) {
            Wait-Process -Id $backend.Id
        }
        else {
            Write-Host "Both services are ready." -ForegroundColor Green
        }
    }
    elseif (Test-PortInUse 5173) {
        throw "Port 5173 is occupied by another application. Stop that process and run npm start again."
    }
    else {
        Set-Location -LiteralPath $projectRoot
        & npm.cmd --prefix frontend run dev -- --host localhost --port 5173 --strictPort
    }
}
finally {
    if ($startedBackend -and $backend -and -not $backend.HasExited) {
        Stop-Process -Id $backend.Id -Force
    }
}
