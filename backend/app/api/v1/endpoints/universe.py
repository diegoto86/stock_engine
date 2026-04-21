from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import db_session
from app.core.config import settings
from app.schemas import SeedUniverseResponse
from app.services.universe.service import seed_universe, universe_summary

router = APIRouter()


@router.post("/seed", response_model=SeedUniverseResponse)
def seed_initial_universe(db: Session = Depends(db_session)) -> SeedUniverseResponse:
    watchlist = Path(settings.data_dir).resolve() / "watchlists" / "manual.txt"
    result = seed_universe(db, watchlist_path=watchlist)
    db.commit()
    return SeedUniverseResponse(**result)


@router.get("")
def get_universe_summary(db: Session = Depends(db_session)) -> dict:
    return universe_summary(db)
