from datetime import datetime, timezone

from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "stock-engine-api",
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
