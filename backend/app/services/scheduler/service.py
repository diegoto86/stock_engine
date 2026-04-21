from apscheduler.schedulers.background import BackgroundScheduler

from app.core.config import settings
from app.services.jobs.service import AnalysisJobService


def build_scheduler(session_factory) -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone=settings.scheduler_timezone)

    def run_daily() -> None:
        with session_factory() as db:
            AnalysisJobService(db).run_daily()

    def run_weekly() -> None:
        with session_factory() as db:
            AnalysisJobService(db).run_weekly()

    def run_quarterly() -> None:
        with session_factory() as db:
            AnalysisJobService(db).run_quarterly()

    scheduler.add_job(
        run_daily,
        "cron",
        hour=settings.scheduler_daily_hour,
        minute=settings.scheduler_daily_minute,
        id="daily_analysis",
        replace_existing=True,
    )
    scheduler.add_job(
        run_weekly,
        "cron",
        day_of_week=settings.scheduler_weekly_day,
        hour=settings.scheduler_weekly_hour,
        minute=settings.scheduler_weekly_minute,
        id="weekly_analysis",
        replace_existing=True,
    )
    scheduler.add_job(
        run_quarterly,
        "cron",
        month="1,4,7,10",
        day=1,
        hour=settings.scheduler_quarterly_hour,
        minute=settings.scheduler_quarterly_minute,
        id="quarterly_fundamentals",
        replace_existing=True,
    )
    return scheduler
