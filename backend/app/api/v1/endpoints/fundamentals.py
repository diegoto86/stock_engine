from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import db_session
from app.schemas import RefreshRequest
from app.services.fundamentals.service import FundamentalsService

router = APIRouter()


@router.post("/refresh")
def refresh_fundamentals(payload: RefreshRequest, db: Session = Depends(db_session)) -> dict:
    return FundamentalsService(db).refresh_symbols(payload.symbols, limit=payload.limit)
