# Scheduled And Batch Jobs

`stock_engine` supports two execution modes for analysis jobs:

1. Manual API-triggered batch jobs.
2. Optional APScheduler jobs inside the FastAPI backend process.

Manual execution remains the default operating mode.

## Current Default

Scheduled jobs are disabled unless explicitly enabled:

```env
SCHEDULER_ENABLED=false
```

With this setting, no background jobs start when the backend starts. The user triggers jobs from the frontend dashboard or via API endpoints.

## Manual Batch Endpoints

The main manual endpoints are:

```text
POST /api/v1/jobs/run-daily
POST /api/v1/jobs/run-weekly
POST /api/v1/jobs/run-quarterly
POST /api/v1/outcomes/refresh
POST /api/v1/reports/generate
```

The daily job runs the normal opportunity pipeline:

```text
market data -> technicals -> fundamentals -> news -> scoring -> report
```

The weekly and quarterly jobs reuse the same service orchestration with broader intended cadence.

## Optional APScheduler Mode

When enabled, APScheduler starts during FastAPI lifespan startup and stops during shutdown. It runs inside the backend process, not as an independent system service.

Configured jobs:

```text
daily_analysis          daily scan
weekly_analysis         weekly scan
quarterly_fundamentals  quarterly refresh/report pass
```

Default schedule settings:

```env
SCHEDULER_TIMEZONE=Europe/Paris
SCHEDULER_DAILY_HOUR=22
SCHEDULER_DAILY_MINUTE=0
SCHEDULER_WEEKLY_DAY=sat
SCHEDULER_WEEKLY_HOUR=8
SCHEDULER_WEEKLY_MINUTE=0
SCHEDULER_QUARTERLY_HOUR=8
SCHEDULER_QUARTERLY_MINUTE=30
```

To enable later, set:

```env
SCHEDULER_ENABLED=true
```

Only one backend instance should run with `SCHEDULER_ENABLED=true`. Running multiple enabled backend processes can duplicate jobs.

## Runtime Requirements

For scheduled mode to be reliable on a local computer:

- PostgreSQL must be running.
- The FastAPI backend must remain running.
- The computer must not sleep during scheduled windows.
- Internet access must be available for yfinance and Finnhub.
- Finnhub/API quotas and keys must remain valid.

If the backend process is closed, the scheduler stops. APScheduler does not make the app self-healing by itself.

## Later Hardening

For always-on operation, use one of:

- Docker Compose with restart policies.
- Windows Task Scheduler to start the backend at login/boot.
- NSSM or WinSW to wrap Uvicorn as a Windows service.
- A small home server/Raspberry Pi deployment.

Until then, manual triggering is the safer operating model.
