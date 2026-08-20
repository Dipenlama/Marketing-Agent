$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$frontendRoot = Join-Path $projectRoot "frontend"

if (-not (Test-Path -LiteralPath (Join-Path $frontendRoot "node_modules"))) {
    throw "Frontend dependencies not installed. Run 'npm install' inside the frontend folder first."
}

# Free port 5173 so Vite does not silently fall back to another port.
$existing = Get-NetTCPConnection -LocalPort 5173 -State Listen -ErrorAction SilentlyContinue
foreach ($connection in $existing) {
    Write-Host "Stopping process $($connection.OwningProcess) already on port 5173..."
    Stop-Process -Id $connection.OwningProcess -Force -ErrorAction SilentlyContinue
}
if ($existing) { Start-Sleep -Seconds 1 }

Set-Location -LiteralPath $frontendRoot
Write-Host "Frontend starting on http://localhost:5173"

# Call Vite directly. Going through "npm run dev -- --host ..." from PowerShell
# drops the "--" separator, and Vite then reads "localhost" as the project root.
$vite = Join-Path $frontendRoot "node_modules\.bin\vite.cmd"
& $vite --host localhost --port 5173 --strictPort
