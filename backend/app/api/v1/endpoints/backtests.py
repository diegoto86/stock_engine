from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import db_session
from app.schemas import BacktestResultRead
from app.services.backtesting.service import BacktestingService
from app.services.seasonality.service import SeasonalityService

router = APIRouter()


@router.get("", response_model=list[BacktestResultRead])
def list_backtests(limit: int = 100, db: Session = Depends(db_session)) -> list[dict]:
    return BacktestingService(db).list_results(limit=limit)


@router.post("/compare")
def run_backtest_comparison(
    symbols: str | None = None,
    limit: int = 25,
    commission_bps: float = 5.0,
    slippage_bps: float = 10.0,
    history_period: str | None = None,
    strategy_name: str | None = None,
    mode: str = "single",
    db: Session = Depends(db_session),
) -> dict:
    parsed_symbols = [symbol.strip() for symbol in symbols.split(",") if symbol.strip()] if symbols else None
    return BacktestingService(db).run_comparison(
        parsed_symbols,
        limit=limit,
        commission_bps=commission_bps,
        slippage_bps=slippage_bps,
        history_period=history_period,
        strategy_name=strategy_name,
        mode=mode,
    )


@router.post("/portfolio")
def run_portfolio_backtest(
    top_n: int = 10,
    rebalance: str = "monthly",
    history_period: str | None = None,
    benchmark_symbol: str = "SPY",
    db: Session = Depends(db_session),
) -> dict:
    return BacktestingService(db).run_portfolio(
        top_n=top_n,
        rebalance=rebalance,
        history_period=history_period,
        benchmark_symbol=benchmark_symbol,
    )


@router.post("/{ticker}")
def run_backtest(
    ticker: str,
    commission_bps: float = 5.0,
    slippage_bps: float = 10.0,
    history_period: str | None = None,
    strategy_name: str | None = None,
    mode: str = "single",
    db: Session = Depends(db_session),
) -> dict:
    return BacktestingService(db).run_for_symbol(
        ticker,
        commission_bps=commission_bps,
        slippage_bps=slippage_bps,
        history_period=history_period,
        strategy_name=strategy_name,
        mode=mode,
    )


@router.get("/{ticker}/seasonality")
def get_seasonality(ticker: str, db: Session = Depends(db_session)) -> dict:
    return SeasonalityService(db).summarize(ticker)
