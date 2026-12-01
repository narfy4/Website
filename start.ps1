$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

$python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "The virtual environment is missing. Run .\setup.ps1 first."
}
if (-not (Test-Path (Join-Path $ProjectRoot ".env"))) {
    throw ".env is missing. Run .\setup.ps1 first."
}

Write-Host "Starting Flask at http://127.0.0.1:5000" -ForegroundColor Green
Write-Host "Press Ctrl+C to stop the website."
& $python (Join-Path $ProjectRoot "run.py")
