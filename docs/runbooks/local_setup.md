# Local Setup Runbook

This MVP phase runs locally without Docker.

## Prerequisites

- Python 3.12
- Node.js 22 or compatible current LTS
- PostgreSQL 16 or compatible local PostgreSQL
- `psql` available on PATH, or a PostgreSQL GUI you prefer

## One-Time Setup

```powershell
cd C:\Users\diego\OneDrive\Desktop\Projects\stock_engine
.\scripts\setup_local.ps1
```

Create the local database if needed:

```powershell
psql -U postgres
```

```sql
CREATE USER stock_engine WITH PASSWORD 'change_me';
CREATE DATABASE stock_engine OWNER stock_engine;
\q
```

Edit `.env` if your local PostgreSQL credentials differ.

## Migrations

```powershell
cd C:\Users\diego\OneDrive\Desktop\Projects\stock_engine\backend
.\.venv\Scripts\alembic upgrade head
```

## Start Backend

```powershell
cd C:\Users\diego\OneDrive\Desktop\Projects\stock_engine\backend
.\.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

## Start Frontend

```powershell
cd C:\Users\diego\OneDrive\Desktop\Projects\stock_engine\frontend
npm run dev
```

## First Data Run

```powershell
Invoke-RestMethod -Method Post http://localhost:8000/api/v1/universe/seed
Invoke-RestMethod -Method Post http://localhost:8000/api/v1/jobs/run-daily?limit=10
Invoke-RestMethod http://localhost:8000/api/v1/opportunities/latest
```

## Optional Configuration

- Set `FINNHUB_API_KEY` in `.env` for company news/context.
- Set SMTP values in `.env` for email sending.
- Without SMTP, reports are still saved as JSON and HTML under `data/reports`.
