from datetime import date

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.repositories import MarketRepository


def _last(series: pd.Series) -> float | None:
    value = series.dropna().iloc[-1] if not series.dropna().empty else None
    return None if value is None or pd.isna(value) else float(value)


def _period_return(series: pd.Series, periods: int) -> float | None:
    if len(series.dropna()) <= periods:
        return None
    current = series.iloc[-1]
    previous = series.iloc[-periods - 1]
    if pd.isna(current) or pd.isna(previous) or previous == 0:
        return None
    return float((current / previous) - 1)


def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


class TechnicalsService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = MarketRepository(db)

    def refresh_symbols(self, symbols: list[str] | None = None, limit: int | None = None) -> dict:
        tickers = (
            [self.repo.upsert_ticker(symbol) for symbol in symbols]
            if symbols
            else self.repo.list_tickers(limit=limit)
        )
        results = [self.refresh_symbol(ticker.symbol) for ticker in tickers]
        self.db.commit()
        return {"refreshed": len(results), "items": results}

    def refresh_symbol(self, symbol: str) -> dict:
        ticker = self.repo.get_ticker(symbol) or self.repo.upsert_ticker(symbol)
        daily = self.repo.get_daily_bars(ticker.id)
        weekly = self.repo.get_weekly_bars(ticker.id)
        if len(daily) < 20:
            return {"symbol": symbol, "status": "insufficient_price_data"}

        df = pd.DataFrame(
            [{"date": row.date, "close": row.close, "volume": row.volume} for row in daily]
        ).dropna(subset=["close"])
        if df.empty:
            return {"symbol": symbol, "status": "no_close_data"}

        close = df["close"]
        volume = df["volume"].fillna(0)
        latest_close = float(close.iloc[-1])
        sma_20 = close.rolling(20).mean()
        sma_50 = close.rolling(50).mean()
        sma_200 = close.rolling(200).mean()
        avg_20d_volume = volume.rolling(20).mean()
        high_3m = close.rolling(63).max()
        high_6m = close.rolling(126).max()
        daily_returns = close.pct_change()

        weekly_rsi = None
        if weekly:
            wdf = pd.DataFrame([{"close": row.close} for row in weekly]).dropna(subset=["close"])
            if len(wdf) >= 15:
                weekly_rsi = _last(rsi(wdf["close"]))

        sma50_value = _last(sma_50)
        sma200_value = _last(sma_200)
        avg_vol = _last(avg_20d_volume)
        values = {
            "close": latest_close,
            "rsi_14_daily": _last(rsi(close)),
            "rsi_14_weekly": weekly_rsi,
            "sma_20": _last(sma_20),
            "sma_50": sma50_value,
            "sma_200": sma200_value,
            "distance_to_sma50": None if not sma50_value else (latest_close / sma50_value) - 1,
            "price_above_sma200": None if not sma200_value else latest_close > sma200_value,
            "avg_20d_volume": avg_vol,
            "relative_volume": None if not avg_vol else float(volume.iloc[-1]) / avg_vol,
            "drawdown_3m": None if pd.isna(high_3m.iloc[-1]) else (latest_close / high_3m.iloc[-1]) - 1,
            "drawdown_6m": None if pd.isna(high_6m.iloc[-1]) else (latest_close / high_6m.iloc[-1]) - 1,
            "momentum_1m": _period_return(close, 21),
            "momentum_3m": _period_return(close, 63),
            "momentum_6m": _period_return(close, 126),
            "volatility_20d": _last(daily_returns.rolling(20).std() * np.sqrt(252)),
        }
        snapshot_date = df["date"].iloc[-1] if isinstance(df["date"].iloc[-1], date) else date.today()
        self.repo.upsert_technical(ticker.id, snapshot_date, values)
        return {"symbol": ticker.symbol, "status": "ok", "snapshot_date": snapshot_date}
