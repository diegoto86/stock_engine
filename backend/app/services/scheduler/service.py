from apscheduler.schedulers.background import BackgroundScheduler

from app.services.jobs.service import AnalysisJobService


def build_scheduler(session_factory) -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone="UTC")

    def run_daily() -> None:
        with session_factory() as db:
            AnalysisJobService(db).run_daily()

    def run_weekly() -> None:
        with session_factory() as db:
            AnalysisJobService(db).run_weekly()

    def run_quarterly() -> None:
        with session_factory() as db:
            AnalysisJobService(db).run_quarterly()

    scheduler.add_job(run_daily, "cron", hour=6, minute=30, id="daily_analysis", replace_existing=True)
    scheduler.add_job(run_weekly, "cron", day_of_week="sat", hour=7, minute=0, id="weekly_analysis", replace_existing=True)
    scheduler.add_job(run_quarterly, "cron", month="1,4,7,10", day=1, hour=7, minute=30, id="quarterly_fundamentals", replace_existing=True)
    return scheduler
