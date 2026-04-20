from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_PATHS = [
    "backend/app/main.py",
    "backend/app/api/v1/router.py",
    "backend/app/api/v1/endpoints/health.py",
    "backend/app/api/v1/endpoints/opportunities.py",
    "backend/app/api/v1/endpoints/reports.py",
    "backend/app/api/v1/endpoints/backtests.py",
    "backend/app/api/v1/endpoints/settings.py",
    "backend/app/api/v1/endpoints/jobs.py",
    "backend/app/core/config.py",
    "backend/app/db/session.py",
    "backend/pyproject.toml",
    "backend/alembic.ini",
    "backend/Dockerfile",
    "frontend/src/main.tsx",
    "frontend/src/App.tsx",
    "frontend/src/layouts/AppLayout.tsx",
    "frontend/package.json",
    "frontend/tsconfig.json",
    "frontend/vite.config.ts",
    "frontend/Dockerfile",
    "frontend/index.html",
    "docs/architecture/overview.md",
    "docs/roadmap/MVP.md",
    "docs/roadmap/V1.md",
    "docs/roadmap/PHASE3.md",
    "docs/runbooks/local_setup.md",
    "scripts/setup_local.ps1",
    "scripts/setup_local.sh",
    ".env.example",
    ".gitignore",
    "docker-compose.yml",
    "README.md",
]


def main() -> int:
    missing = [path for path in EXPECTED_PATHS if not (ROOT / path).exists()]
    if missing:
        print("Missing scaffold paths:")
        for path in missing:
            print(f"- {path}")
        return 1
    print(f"Scaffold check passed: {len(EXPECTED_PATHS)} expected files found.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
