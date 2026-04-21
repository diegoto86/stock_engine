from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import db_session
from app.schemas import BacktestResultRead
from app.services.backtesting.service import BacktestingService
from app.services.seasonality.service import SeasonalityService

router = APIRouter()


@router.get("", response_model=list[BacktestResultRead])
def list_backtests(db: Session = Depends(db_session)) -> list[dict]:
    return BacktestingService(db).list_results()


@router.post("/compare")
def run_backtest_comparison(
    symbols: str | None = None,
    limit: int = 25,
    commission_bps: float = 5.0,
    slippage_bps: float = 10.0,
    history_period: str | None = None,
    db: Session = Depends(db_session),
) -> dict:
    parsed_symbols = [symbol.strip() for symbol in symbols.split(",") if symbol.strip()] if symbols else None
    return BacktestingService(db).run_comparison(
        parsed_symbols,
        limit=limit,
        commission_bps=commission_bps,
        slippage_bps=slippage_bps,
        history_period=history_period,
    )


@router.post("/{ticker}")
def run_backtest(
    ticker: str,
    commission_bps: float = 5.0,
    slippage_bps: float = 10.0,
    history_period: str | None = None,
    db: Session = Depends(db_session),
) -> dict:
    return BacktestingService(db).run_for_symbol(
        ticker,
        commission_bps=commission_bps,
        slippage_bps=slippage_bps,
        history_period=history_period,
    )


@router.get("/{ticker}/seasonality")
def get_seasonality(ticker: str, db: Session = Depends(db_session)) -> dict:
    return SeasonalityService(db).summarize(ticker)
