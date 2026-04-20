#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

if [ ! -f ".env" ]; then
  cp .env.example .env
  echo "Created .env from .env.example. Edit it if your PostgreSQL credentials differ."
fi

echo "Creating backend virtual environment..."
cd backend
if [ ! -d ".venv" ]; then
  python -m venv .venv
fi
./.venv/bin/python -m pip install --upgrade pip
./.venv/bin/python -m pip install -e '.[dev]'
cd ..

echo "Installing frontend dependencies..."
cd frontend
npm install
cd ..

echo "Local setup complete."
echo "Next:"
echo "  1. Ensure PostgreSQL is running and database/user exist."
echo "  2. cd backend && ./.venv/bin/alembic upgrade head"
echo "  3. cd backend && ./.venv/bin/uvicorn app.main:app --reload"
echo "  4. cd frontend && npm run dev"
