from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import db_session
from app.repositories import MarketRepository
from app.schemas import StockDetailRead

router = APIRouter()


@router.get("/{ticker}", response_model=StockDetailRead)
def get_stock_detail(ticker: str, db: Session = Depends(db_session)) -> StockDetailRead:
    repo = MarketRepository(db)
    ticker_row = repo.get_ticker(ticker)
    if not ticker_row:
        raise HTTPException(status_code=404, detail="Ticker not found")
    return StockDetailRead(
        ticker=ticker_row,
        latest_score=repo.latest_score(ticker_row.id),
        latest_fundamental=repo.latest_fundamental(ticker_row.id),
        latest_technical=repo.latest_technical(ticker_row.id),
        recent_news=repo.recent_news(ticker_row.id),
        recent_prices=repo.get_daily_bars(ticker_row.id, limit=90),
    )
