from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import db_session
from app.schemas import RefreshRequest
from app.services.market_data.service import MarketDataService

router = APIRouter()


@router.post("/refresh")
def refresh_market_data(payload: RefreshRequest, db: Session = Depends(db_session)) -> dict:
    return MarketDataService(db).refresh_symbols(payload.symbols, period=payload.period, limit=payload.limit)


@router.get("/{ticker}/daily")
def get_daily_prices(ticker: str, limit: int = 250, db: Session = Depends(db_session)) -> dict:
    rows = MarketDataService(db).get_daily_prices(ticker, limit=limit)
    return {"symbol": ticker.upper(), "count": len(rows), "items": rows}
