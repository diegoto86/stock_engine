from datetime import date
from typing import Any

import yfinance as yf
from sqlalchemy.orm import Session

from app.repositories import MarketRepository


def _num(info: dict[str, Any], key: str) -> float | None:
    value = info.get(key)
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class FundamentalsService:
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
        ticker = self.repo.upsert_ticker(symbol)
        info = yf.Ticker(symbol).info or {}
        ticker.name = info.get("shortName") or info.get("longName") or ticker.name
        free_cash_flow = _num(info, "freeCashflow")
        values = {
            "market_cap": _num(info, "marketCap"),
            "sector": info.get("sector"),
            "industry": info.get("industry"),
            "revenue_growth": _num(info, "revenueGrowth"),
            "earnings_growth": _num(info, "earningsGrowth"),
            "operating_margin": _num(info, "operatingMargins"),
            "trailing_pe": _num(info, "trailingPE"),
            "forward_pe": _num(info, "forwardPE"),
            "price_to_book": _num(info, "priceToBook"),
            "debt_to_equity": _num(info, "debtToEquity"),
            "free_cash_flow_positive": None if free_cash_flow is None else free_cash_flow > 0,
            "return_on_equity": _num(info, "returnOnEquity"),
            "raw": {key: info.get(key) for key in sorted(info.keys())[:200]},
        }
        self.repo.upsert_fundamental(ticker.id, date.today(), values)
        self.repo.upsert_company(
            ticker.id,
            {
                "sector": values["sector"],
                "industry": values["industry"],
                "country": info.get("country"),
                "website": info.get("website"),
            },
        )
        return {"symbol": ticker.symbol, "status": "ok", "fields_found": sum(v is not None for v in values.values())}
