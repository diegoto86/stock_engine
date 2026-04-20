import pandas as pd
from sqlalchemy.orm import Session
from statsmodels.tsa.seasonal import STL

from app.repositories import MarketRepository


class SeasonalityService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = MarketRepository(db)

    def summarize(self, symbol: str) -> dict:
        ticker = self.repo.get_ticker(symbol)
        if not ticker:
            return {"symbol": symbol, "status": "not_found"}
        bars = self.repo.get_daily_bars(ticker.id)
        if len(bars) < 90:
            return {"symbol": symbol, "status": "insufficient_data"}
        df = pd.DataFrame([{"date": b.date, "close": b.close} for b in bars]).dropna()
        df["date"] = pd.to_datetime(df["date"])
        df = df.set_index("date").sort_index()
        monthly = df["close"].resample("ME").last().pct_change().dropna()
        by_month = monthly.groupby(monthly.index.month).mean()
        stl_summary = None
        if len(df) >= 730:
            result = STL(df["close"], period=252, robust=True).fit()
            stl_summary = {
                "latest_trend": float(result.trend.dropna().iloc[-1]),
                "latest_seasonal": float(result.seasonal.dropna().iloc[-1]),
            }
        return {
            "symbol": symbol,
            "status": "ok",
            "average_monthly_return": {str(k): float(v) for k, v in by_month.items()},
            "best_month": int(by_month.idxmax()) if not by_month.empty else None,
            "worst_month": int(by_month.idxmin()) if not by_month.empty else None,
            "stl": stl_summary,
        }
