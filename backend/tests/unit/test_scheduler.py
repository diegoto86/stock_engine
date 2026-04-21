from app.core.config import Settings
from app.services.scheduler.service import build_scheduler


def test_scheduler_is_disabled_by_default() -> None:
    settings = Settings()

    assert settings.scheduler_enabled is False


def test_scheduler_builds_expected_jobs() -> None:
    scheduler = build_scheduler(lambda: None)

    assert {job.id for job in scheduler.get_jobs()} == {
        "daily_analysis",
        "weekly_analysis",
        "quarterly_fundamentals",
    }
