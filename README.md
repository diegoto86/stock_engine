# stock_engine

stock_engine is a local-first stock research application for identifying potential buy opportunities using deterministic fundamental, technical, and recent news/context filters.

It is not an auto-trading system. It does not connect to brokers or place trades.

## MVP Architecture

- FastAPI backend owns ingestion, database access, scoring, reports, jobs, backtests, and API endpoints.
- PostgreSQL stores tickers, companies, OHLCV bars, fundamentals, indicators, news, scores, reports, jobs, and backtest results.
- React/Vite frontend provides a local dashboard for running jobs and reviewing ranked opportunities.
- yfinance provides OHLCV and available fundamentals.
- Finnhub is optional for news/context. If no API key is configured, the pipeline continues with neutral context.
- SMTP is optional. If SMTP is not configured, reports are saved and email output is available as a preview.

Docker files remain in the repo from the scaffold, but this MVP phase is intended to run locally without Docker.

## Local Setup on Windows

From PowerShell:

```powershell
cd C:\Users\diego\OneDrive\Desktop\Projects\stock_engine
.\scripts\setup_local.ps1
```

Create the PostgreSQL database and user if they do not already exist:

```powershell
psql -U postgres
```

```sql
CREATE USER stock_engine WITH PASSWORD 'change_me';
CREATE DATABASE stock_engine OWNER stock_engine;
\q
```

Run migrations:

```powershell
cd C:\Users\diego\OneDrive\Desktop\Projects\stock_engine\backend
.\.venv\Scripts\alembic upgrade head
```

Start the backend:

```powershell
cd C:\Users\diego\OneDrive\Desktop\Projects\stock_engine\backend
.\.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

Start the frontend in a second PowerShell window:

```powershell
cd C:\Users\diego\OneDrive\Desktop\Projects\stock_engine\frontend
npm run dev
```

Open:

- Frontend: `http://localhost:5173`
- Backend health: `http://localhost:8000/api/v1/health`

## First MVP Run

After backend and frontend are running:

```powershell
Invoke-RestMethod -Method Post http://localhost:8000/api/v1/universe/seed
Invoke-RestMethod -Method Post http://localhost:8000/api/v1/jobs/run-daily?limit=10
Invoke-RestMethod http://localhost:8000/api/v1/opportunities/latest
```

The Dashboard page also has a `Seed, refresh, run daily` button for the same first-pass workflow.

## Key Endpoints

- `GET /api/v1/health`
- `POST /api/v1/universe/seed`
- `POST /api/v1/market-data/refresh`
- `POST /api/v1/fundamentals/refresh`
- `POST /api/v1/news/refresh`
- `POST /api/v1/opportunities/score`
- `GET /api/v1/opportunities/latest`
- `GET /api/v1/stocks/{ticker}`
- `POST /api/v1/jobs/run-daily`
- `POST /api/v1/jobs/run-weekly`
- `POST /api/v1/jobs/run-quarterly`
- `POST /api/v1/reports/generate`
- `GET /api/v1/reports/latest`
- `POST /api/v1/backtests/{ticker}`
- `GET /api/v1/backtests/{ticker}/seasonality`

## Folder Structure

```text
backend/   FastAPI app, SQLAlchemy models, services, repositories, migrations, tests
frontend/  React TypeScript app built with Vite
docs/      Architecture, roadmap, and runbooks
scripts/   Local setup and scaffold validation utilities
data/      Local ignored data folders for raw data, snapshots, reports, and backtests
```

## MVP Limitations

- Universe seed includes an expanded large-cap watch universe across Nasdaq 100 names, S&P 500 leaders, and selected European large caps. Index membership is curated in code and should be refreshed periodically.
- yfinance data can be incomplete or rate-limited.
- Finnhub news is skipped unless `FINNHUB_API_KEY` is configured.
- SMTP email sending is skipped unless SMTP settings are configured.
- Backtesting is intentionally simple and should not be treated as investment advice.
