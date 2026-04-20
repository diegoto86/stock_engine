from fastapi import APIRouter

from app.core.config import settings
from app.schemas import SettingsRead

router = APIRouter()


@router.get("", response_model=SettingsRead)
def get_runtime_settings() -> SettingsRead:
    return SettingsRead(
        app_name=settings.app_name,
        environment=settings.environment,
        api_prefix=settings.api_v1_prefix,
        database_url_configured=bool(settings.sqlalchemy_database_uri),
        finnhub_configured=bool(settings.finnhub_api_key) and not settings.finnhub_api_key.startswith("your_"),
        smtp_configured=bool(settings.smtp_host and settings.smtp_from and settings.smtp_to)
        and not str(settings.smtp_host).startswith("smtp.example"),
        data_dir=settings.data_dir,
    )
