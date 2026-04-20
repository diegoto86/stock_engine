$ErrorActionPreference = "Stop"

Push-Location (Split-Path -Parent $PSScriptRoot)

if (-not (Test-Path ".env")) {
  Copy-Item ".env.example" ".env"
  Write-Host "Created .env from .env.example. Edit it if your PostgreSQL credentials differ."
}

Write-Host "Creating backend virtual environment..."
Push-Location "backend"
if (-not (Test-Path ".venv")) {
  python -m venv .venv
}
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -e .[dev]
Pop-Location

Write-Host "Installing frontend dependencies..."
Push-Location "frontend"
npm install
Pop-Location

Write-Host "Local setup complete."
Write-Host "Next:"
Write-Host "  1. Ensure PostgreSQL is running and database/user exist."
Write-Host "  2. cd backend; .\.venv\Scripts\alembic upgrade head"
Write-Host "  3. cd backend; .\.venv\Scripts\uvicorn app.main:app --reload"
Write-Host "  4. cd frontend; npm run dev"

Pop-Location
