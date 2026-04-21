from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.repositories import MarketRepository
from app.services.fundamentals.service import FundamentalsService
from app.services.market_data.service import MarketDataService
from app.services.news.service import NewsService
from app.services.reports.service import ReportService
from app.services.scoring.service import ScoringService
from app.services.technicals.service import TechnicalsService


class AnalysisJobService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = MarketRepository(db)

    def run_daily(self, limit: int | None = None) -> dict:
        return self._run("daily", limit=limit, refresh_fundamentals=True)

    def run_weekly(self, limit: int | None = None) -> dict:
        return self._run("weekly", limit=limit, refresh_fundamentals=True)

    def run_quarterly(self, limit: int | None = None) -> dict:
        return self._run("quarterly", limit=limit, refresh_fundamentals=True)

    def _run(self, job_name: str, limit: int | None, refresh_fundamentals: bool) -> dict:
        started = datetime.now(timezone.utc)
        run = self.repo.create_job_run(job_name, started, "running")
        try:
            MarketDataService(self.db).refresh_symbols(limit=limit)
            TechnicalsService(self.db).refresh_symbols(limit=limit)
            if refresh_fundamentals:
                FundamentalsService(self.db).refresh_symbols(limit=limit)
            NewsService(self.db).refresh_symbols(limit=limit)
            ScoringService(self.db).score_all(limit=limit)
            report = ReportService(self.db).generate(report_type=job_name if job_name != "quarterly" else "weekly")
            self.repo.complete_job_run(run, "completed", f"Generated report {report['report_id']}")
            self.db.commit()
            return {"status": "completed", "job": job_name, "message": "Analysis job completed", "report_id": report["report_id"]}
        except Exception as exc:
            self.repo.complete_job_run(run, "failed", str(exc))
            self.db.commit()
            raise
