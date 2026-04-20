from datetime import datetime, timedelta, timezone

import finnhub
from sqlalchemy.orm import Session

from app.core.config import settings
from app.repositories import MarketRepository

POSITIVE = {"beat", "beats", "upgrade", "raises", "growth", "record", "strong", "approval", "partnership"}
CAUTION = {"miss", "downgrade", "cuts", "weak", "slows", "probe", "investigation", "recall"}
HIGH_RISK = {"fraud", "bankruptcy", "lawsuit", "sanction", "crash", "default", "delisting"}


def classify_context(text: str) -> str:
    lowered = text.lower()
    if any(word in lowered for word in HIGH_RISK):
        return "high_risk"
    if any(word in lowered for word in CAUTION):
        return "caution"
    if any(word in lowered for word in POSITIVE):
        return "positive"
    return "neutral"


class NewsService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = MarketRepository(db)

    def refresh_symbols(self, symbols: list[str] | None = None, limit: int | None = None) -> dict:
        tickers = (
            [self.repo.upsert_ticker(symbol) for symbol in symbols]
            if symbols
            else self.repo.list_tickers(limit=limit)
        )
        if not settings.finnhub_api_key or settings.finnhub_api_key.startswith("your_"):
            return {"status": "skipped", "reason": "FINNHUB_API_KEY not configured", "refreshed": 0}
        results = []
        errors = []
        for ticker in tickers:
            try:
                results.append(self.refresh_symbol(ticker.symbol))
            except Exception as exc:
                errors.append({"symbol": ticker.symbol, "error": str(exc)})
        self.db.commit()
        status = "partial" if errors else "ok"
        return {"status": status, "refreshed": len(results), "items": results, "errors": errors}

    def refresh_symbol(self, symbol: str) -> dict:
        ticker = self.repo.upsert_ticker(symbol)
        client = finnhub.Client(api_key=settings.finnhub_api_key)
        today = datetime.now(timezone.utc).date()
        start = today - timedelta(days=14)
        raw_items = client.company_news(symbol, _from=start.isoformat(), to=today.isoformat()) or []
        events = []
        for item in raw_items[:20]:
            headline = item.get("headline") or ""
            summary = item.get("summary") or ""
            source_url = item.get("url") or f"finnhub:{symbol}:{item.get('id', headline)}"
            published_at = None
            if item.get("datetime"):
                published_at = datetime.fromtimestamp(int(item["datetime"]), tz=timezone.utc)
            events.append(
                {
                    "published_at": published_at,
                    "headline": headline[:500],
                    "summary": summary,
                    "source": item.get("source"),
                    "source_url": source_url[:1000],
                    "context_label": classify_context(f"{headline} {summary}"),
                }
            )
        inserted = self.repo.upsert_news(ticker.id, events)
        return {"symbol": symbol, "inserted": inserted}
