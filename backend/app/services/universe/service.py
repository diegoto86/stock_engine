from pathlib import Path

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from app.models import FundamentalSnapshot, NewsEvent, PriceBarDaily, ScoreSnapshot, TechnicalSnapshot, Ticker
from app.repositories import MarketRepository
from app.services.data_quality.service import DataQualityService


NASDAQ_100 = [
    "AAPL", "MSFT", "NVDA", "AMZN", "META", "AVGO", "GOOGL", "GOOG", "TSLA", "COST",
    "NFLX", "AMD", "PEP", "ADBE", "CSCO", "QCOM", "TMUS", "INTU", "AMAT", "BKNG",
]

SP500_SAMPLE = [
    "JPM", "V", "MA", "UNH", "HD", "PG", "JNJ", "XOM", "LLY", "ABBV",
    "MRK", "KO", "BAC", "WMT", "CRM", "MCD", "ORCL", "ACN", "LIN", "DIS",
]

EUROPE_LARGE_CAPS = [
    "ASML.AS", "SAP.DE", "NESN.SW", "NOVO-B.CO", "MC.PA", "OR.PA", "SIE.DE",
    "AZN.L", "SHEL.L", "ULVR.L", "AIR.PA", "RMS.PA", "SAN.PA", "TTE.PA",
]


def seed_universe(db: Session, watchlist_path: Path | None = None) -> dict[str, object]:
    repo = MarketRepository(db)
    seeded = 0
    for symbol in NASDAQ_100:
        repo.upsert_ticker(symbol, universe="nasdaq_100", region="US")
        seeded += 1
    for symbol in SP500_SAMPLE:
        repo.upsert_ticker(symbol, universe="sp500_seed", region="US")
        seeded += 1
    for symbol in EUROPE_LARGE_CAPS:
        repo.upsert_ticker(symbol, universe="europe_large_cap", region="Europe")
        seeded += 1

    if watchlist_path and watchlist_path.exists():
        for line in watchlist_path.read_text(encoding="utf-8").splitlines():
            symbol = line.strip().upper()
            if not symbol or symbol.startswith("#"):
                continue
            repo.upsert_ticker(symbol, universe="manual_watchlist")
            seeded += 1

    repo.set_setting(
        "seeded_universes",
        {"universes": ["nasdaq_100", "sp500_seed", "europe_large_cap", "manual_watchlist"]},
    )
    return {
        "seeded": seeded,
        "universes": ["nasdaq_100", "sp500_seed", "europe_large_cap", "manual_watchlist"],
    }


def universe_summary(db: Session) -> dict[str, object]:
    repo = MarketRepository(db)
    tickers = repo.list_tickers(limit=None)
    quality = DataQualityService(db)
    acceptable = 0
    for ticker in tickers:
        if quality.evaluate_symbol(ticker.symbol)["is_acceptable"]:
            acceptable += 1

    by_universe = {
        universe: count
        for universe, count in db.execute(
            select(Ticker.universe, func.count(Ticker.id))
            .where(Ticker.is_active.is_(True))
            .group_by(Ticker.universe)
            .order_by(Ticker.universe)
        )
    }
    return {
        "total_active": len(tickers),
        "by_universe": by_universe,
        "funnel": {
            "universe": len(tickers),
            "with_price_data": _distinct_ticker_count(db, PriceBarDaily.ticker_id),
            "with_fundamentals": _distinct_ticker_count(db, FundamentalSnapshot.ticker_id),
            "with_technicals": _distinct_ticker_count(db, TechnicalSnapshot.ticker_id),
            "with_news": _distinct_ticker_count(db, NewsEvent.ticker_id),
            "with_scores": _distinct_ticker_count(db, ScoreSnapshot.ticker_id),
            "data_quality_acceptable": acceptable,
        },
        "symbols": [
            {
                "symbol": ticker.symbol,
                "name": ticker.name,
                "region": ticker.region,
                "universe": ticker.universe,
            }
            for ticker in tickers
        ],
    }


def _distinct_ticker_count(db: Session, column: object) -> int:
    return int(db.scalar(select(func.count(distinct(column)))) or 0)
