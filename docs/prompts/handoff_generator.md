# Handoff Generator Prompt

Use this prompt to generate a fresh technical handoff for `stock_engine`.

## Purpose

Create a compact, high-signal Markdown handoff that lets a new Codex session continue work without needing prior chat context.

## Output Location

Every run must create a **new file** in:

```text
docs/handoffs/
```

Never overwrite an existing handoff.

## Filename Rule

Use this exact filename pattern:

```text
handoff_YYYYMMDD_HHMMSS_vN.md
```

Rules:

- `YYYYMMDD_HHMMSS` must be the current local timestamp.
- `vN` must be one greater than the highest existing handoff version in `docs/handoffs`.
- If version detection is ambiguous, inspect existing filenames and choose the next integer.
- Example:

```text
docs/handoffs/handoff_20260421_162914_v5.md
```

## Required Inputs To Inspect

Before writing the handoff, inspect:

- `git status --short`
- `git log --oneline -12`
- `docs/handoffs/`
- `README.md`
- `docker-compose.yml`
- `backend/app/core/config.py`
- `backend/app/api/v1/router.py`
- `backend/app/models/domain.py`
- `backend/app/repositories/market_repository.py`
- `backend/app/services/`
- `frontend/src/api/client.ts`
- `frontend/src/pages/Dashboard.tsx`
- any newly modified or untracked files

## Required Content

The handoff must include these sections:

1. `Objective`
2. `Runtime State`
3. `Architecture`
4. `Key Files`
5. `Implemented Features`
6. `API Surface`
7. `Data Model`
8. `Scoring And Analysis Logic`
9. `Frontend State`
10. `Recent Fixes`
11. `Validation`
12. `Known Issues`
13. `Next Priorities`
14. `Continuation Prompt`

## Style Rules

- Markdown only.
- Be concise and dense.
- Prefer concrete paths, endpoints, commands, and commit hashes.
- Do not include conversational explanation.
- Do not include secrets or API keys.
- Clearly distinguish:
  - committed work
  - uncommitted work
  - runtime/database state
- Mention any migrations that were created or applied.
- Mention the active frontend/backend URLs.
- Include the latest successful validation commands/results.

## Current Project Facts To Preserve

Keep these project constraints unless the codebase proves otherwise:

- `stock_engine` is local-first.
- It is a research/decision-support tool, not an auto-trading system.
- No broker integration.
- No ML in the current MVP; deterministic scoring only.
- yfinance is the current market/fundamental data source.
- Finnhub is optional for news/context and may reject some European tickers.
- PostgreSQL is the persistence layer.
- Docker Compose is currently the reliable backend/PostgreSQL runtime.

## Freshness Rule

If a fact can be checked locally, check it locally instead of copying old handoff text.

## Final Action

After writing the file:

1. Verify it exists with `Get-ChildItem docs\handoffs`.
2. Report the new handoff path.
3. Report whether it is committed or uncommitted.
