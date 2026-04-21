import pandas as pd
import yfinance as yf
from sqlalchemy.orm import Session

from app.core.config import settings
from app.repositories import MarketRepository


def _clean_float(value: object) -> float | None:
    if value is None or pd.isna(value):
        return None
    return float(value)


def _clean_int(value: object) -> int | None:
    if value is None or pd.isna(value):
        return None
    return int(value)


class MarketDataService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = MarketRepository(db)

    def refresh_symbols(self, symbols: list[str] | None = None, period: str | None = None, limit: int | None = None) -> dict:
        tickers = (
            [self.repo.upsert_ticker(symbol) for symbol in symbols]
            if symbols
            else self.repo.list_tickers(limit=limit)
        )
        period = period or settings.default_history_period
        results = []
        for ticker in tickers:
            results.append(self.refresh_symbol(ticker.symbol, period=period))
        self.db.commit()
        return {"refreshed": len(results), "items": results}

    def refresh_symbol(self, symbol: str, period: str = "2y") -> dict:
        ticker = self.repo.upsert_ticker(symbol)
        frame = yf.download(ticker.symbol, period=period, interval="1d", auto_adjust=False, progress=False)
        if frame.empty:
            return {"symbol": ticker.symbol, "daily_rows": 0, "weekly_rows": 0, "status": "no_data"}

        if isinstance(frame.columns, pd.MultiIndex):
            frame.columns = frame.columns.get_level_values(0)
        frame = frame.reset_index()
        frame["Date"] = pd.to_datetime(frame["Date"]).dt.date

        daily_rows = [
            {
                "ticker_id": ticker.id,
                "date": row["Date"],
                "open": _clean_float(row.get("Open")),
                "high": _clean_float(row.get("High")),
                "low": _clean_float(row.get("Low")),
                "close": _clean_float(row.get("Close")),
                "adjusted_close": _clean_float(row.get("Adj Close", row.get("Close"))),
                "volume": _clean_int(row.get("Volume")),
            }
            for _, row in frame.iterrows()
        ]

        weekly = self._derive_weekly(frame)
        weekly_rows = [
            {
                "ticker_id": ticker.id,
                "week_start": row["week_start"],
                "open": _clean_float(row.get("Open")),
                "high": _clean_float(row.get("High")),
                "low": _clean_float(row.get("Low")),
                "close": _clean_float(row.get("Close")),
                "adjusted_close": _clean_float(row.get("Adj Close", row.get("Close"))),
                "volume": _clean_int(row.get("Volume")),
            }
            for _, row in weekly.iterrows()
        ]

        daily_count = self.repo.upsert_daily_bars(daily_rows)
        weekly_count = self.repo.upsert_weekly_bars(weekly_rows)
        return {
            "symbol": ticker.symbol,
            "daily_rows": daily_count,
            "weekly_rows": weekly_count,
            "latest_date": max((row["date"] for row in daily_rows), default=None),
            "status": "ok",
        }

    def get_daily_prices(self, symbol: str, limit: int = 250) -> list:
        ticker = self.repo.get_ticker(symbol)
        if not ticker:
            return []
        return self.repo.get_daily_bars(ticker.id, limit=limit)

    def _derive_weekly(self, frame: pd.DataFrame) -> pd.DataFrame:
        work = frame.copy()
        work["Date"] = pd.to_datetime(work["Date"])
        work = work.set_index("Date").sort_index()
        agg = {
            "Open": "first",
            "High": "max",
            "Low": "min",
            "Close": "last",
            "Adj Close": "last",
            "Volume": "sum",
        }
        weekly = work.resample("W-FRI").agg({k: v for k, v in agg.items() if k in work.columns}).dropna(how="all")
        weekly = weekly.reset_index()
        weekly["week_start"] = (weekly["Date"] - pd.to_timedelta(weekly["Date"].dt.weekday, unit="D")).dt.date
        return weekly
