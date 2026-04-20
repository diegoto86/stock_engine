from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import db_session
from app.services.outcomes.service import OutcomeService

router = APIRouter()


@router.get("")
def list_outcomes(limit: int = 100, db: Session = Depends(db_session)) -> list[dict]:
    return OutcomeService(db).list_outcomes(limit=limit)


@router.post("/refresh")
def refresh_outcomes(limit: int = 500, db: Session = Depends(db_session)) -> dict:
    return OutcomeService(db).refresh(limit=limit)
