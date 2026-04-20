# Architecture Overview

stock_engine is local-first by design. The application stores its own snapshots, runs deterministic scans locally, and keeps external dependencies limited to data providers and optional SMTP delivery.

## Why This Architecture

FastAPI gives a small but production-usable backend surface for manual execution, scheduled jobs, and frontend access. SQLAlchemy and Alembic keep the data model explicit and migration-friendly. PostgreSQL is used from the start so the local MVP can grow into a Raspberry Pi, mini server, or home server without changing persistence strategy.

React, TypeScript, and Vite provide a lightweight frontend that can evolve from a dashboard into a richer research console. Docker Compose keeps local startup repeatable across machines.

## Data Flow

1. Universe service selects symbols from configured markets and watchlists.
2. Market data service fetches prices and selected fundamentals from yfinance.
3. News service fetches recent company and market context from Finnhub when an API key is configured.
4. Technical, fundamental, and context filters run deterministic rules.
5. Scoring service combines rule outputs into transparent opportunity scores.
6. Reports service writes daily artifacts under `data/reports` and sends optional email summaries.
7. API endpoints expose opportunities, reports, backtests, settings, and job triggers to the frontend.

## Boundaries

The backend owns business rules and persistence. The frontend renders research workflows and invokes backend endpoints. Data providers are isolated behind service modules so they can be replaced later without changing the API surface.
