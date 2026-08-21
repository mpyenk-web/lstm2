# PowerShell startup helper script for the Python backend.
if (-not (Test-Path .venv)) {
    Write-Host "Virtual environment not found. Creating one..." -ForegroundColor Cyan
    python -m venv .venv
}

Write-Host "Activating virtual environment..." -ForegroundColor Cyan
. .venv/Scripts/Activate.ps1

Write-Host "Ensuring dependencies are installed..." -ForegroundColor Cyan
pip install -r requirements.txt

Write-Host "Starting FastAPI Backend server (port 8000)..." -ForegroundColor Cyan
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
