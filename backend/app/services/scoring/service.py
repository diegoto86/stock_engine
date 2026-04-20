from datetime import date

from sqlalchemy.orm import Session

from app.models import FundamentalSnapshot, NewsEvent, TechnicalSnapshot
from app.repositories import MarketRepository


def _score_bool(value: bool | None, positive: float = 10) -> float:
    if value is None:
        return positive / 2
    return positive if value else 0


class ScoringService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = MarketRepository(db)

    def score_all(self, symbols: list[str] | None = None, limit: int | None = None) -> dict:
        tickers = (
            [self.repo.upsert_ticker(symbol) for symbol in symbols]
            if symbols
            else self.repo.list_tickers(limit=limit)
        )
        items = [self.score_symbol(ticker.symbol) for ticker in tickers]
        self.db.commit()
        return {"scored": len(items), "items": items}

    def score_symbol(self, symbol: str) -> dict:
        ticker = self.repo.get_ticker(symbol) or self.repo.upsert_ticker(symbol)
        fundamental = self.repo.latest_fundamental(ticker.id)
        technical = self.repo.latest_technical(ticker.id)
        news = self.repo.recent_news(ticker.id, limit=10)

        fundamental_score, fundamental_reasons = self._fundamental_score(fundamental)
        technical_score, technical_reasons = self._technical_score(technical)
        context_score, context_reasons = self._context_score(news)

        composite = round((0.40 * fundamental_score) + (0.45 * technical_score) + (0.15 * context_score), 2)
        action = self._action_label(composite, fundamental_score, technical_score, context_score)
        reasons = fundamental_reasons + technical_reasons + context_reasons
        snapshot_date = technical.snapshot_date if technical else date.today()
        self.repo.upsert_score(
            ticker.id,
            snapshot_date,
            {
                "fundamental_score": fundamental_score,
                "technical_score": technical_score,
                "context_score": context_score,
                "composite_score": composite,
                "action_label": action,
                "reasons": reasons[:12],
            },
        )
        return {"symbol": symbol, "composite_score": composite, "action_label": action, "reasons": reasons[:5]}

    def _fundamental_score(self, f: FundamentalSnapshot | None) -> tuple[float, list[str]]:
        if not f:
            return 50.0, ["No fundamental snapshot yet; neutral fundamental score"]
        score = 40.0
        reasons: list[str] = []
        if f.revenue_growth is not None:
            score += 12 if f.revenue_growth > 0.08 else 4 if f.revenue_growth > 0 else -8
            reasons.append(f"Revenue growth {f.revenue_growth:.1%}")
        if f.earnings_growth is not None:
            score += 12 if f.earnings_growth > 0.08 else 4 if f.earnings_growth > 0 else -8
            reasons.append(f"Earnings growth {f.earnings_growth:.1%}")
        if f.operating_margin is not None:
            score += 12 if f.operating_margin > 0.15 else 5 if f.operating_margin > 0.05 else -5
            reasons.append(f"Operating margin {f.operating_margin:.1%}")
        if f.trailing_pe is not None:
            score += 8 if 0 < f.trailing_pe < 30 else -6 if f.trailing_pe > 60 else 0
            reasons.append(f"Trailing PE {f.trailing_pe:.1f}")
        if f.return_on_equity is not None:
            score += 8 if f.return_on_equity > 0.12 else 2 if f.return_on_equity > 0 else -4
            reasons.append(f"ROE {f.return_on_equity:.1%}")
        score += _score_bool(f.free_cash_flow_positive, 8)
        if f.free_cash_flow_positive is not None:
            reasons.append("Positive free cash flow" if f.free_cash_flow_positive else "Free cash flow not positive")
        return round(max(0, min(100, score)), 2), reasons or ["Limited fundamental data; neutral-biased score"]

    def _technical_score(self, t: TechnicalSnapshot | None) -> tuple[float, list[str]]:
        if not t:
            return 50.0, ["No technical snapshot yet; neutral technical score"]
        score = 45.0
        reasons: list[str] = []
        if t.price_above_sma200 is not None:
            score += 18 if t.price_above_sma200 else -12
            reasons.append("Price above SMA200" if t.price_above_sma200 else "Price below SMA200")
        if t.rsi_14_daily is not None:
            if 35 <= t.rsi_14_daily <= 55:
                score += 14
                reasons.append(f"Constructive daily RSI {t.rsi_14_daily:.1f}")
            elif t.rsi_14_daily < 30:
                score += 8
                reasons.append(f"Oversold daily RSI {t.rsi_14_daily:.1f}")
            elif t.rsi_14_daily > 75:
                score -= 8
                reasons.append(f"Extended daily RSI {t.rsi_14_daily:.1f}")
        if t.distance_to_sma50 is not None:
            score += 10 if -0.08 <= t.distance_to_sma50 <= 0.05 else -4
            reasons.append(f"Distance to SMA50 {t.distance_to_sma50:.1%}")
        if t.drawdown_3m is not None:
            score += 8 if -0.20 <= t.drawdown_3m <= -0.04 else -6 if t.drawdown_3m < -0.35 else 0
            reasons.append(f"Drawdown from 3m high {t.drawdown_3m:.1%}")
        if t.relative_volume is not None and t.relative_volume > 1.5:
            score += 5
            reasons.append(f"Elevated relative volume {t.relative_volume:.1f}x")
        return round(max(0, min(100, score)), 2), reasons

    def _context_score(self, news: list[NewsEvent]) -> tuple[float, list[str]]:
        if not news:
            return 70.0, ["No recent risk news found or Finnhub not configured"]
        labels = [item.context_label for item in news]
        if "high_risk" in labels:
            return 20.0, ["Recent high-risk news keyword detected"]
        if "caution" in labels:
            return 45.0, ["Recent cautionary news keyword detected"]
        if "positive" in labels:
            return 85.0, ["Recent positive news keyword detected"]
        return 70.0, ["Recent news context is neutral"]

    def _action_label(self, composite: float, fundamental: float, technical: float, context: float) -> str:
        if context < 35:
            return "risky_drop"
        if composite >= 75 and fundamental >= 65 and technical >= 65:
            return "buy_now"
        if composite >= 65:
            return "watch_closely"
        if fundamental >= 70 and technical < 55:
            return "quality_but_wait"
        if composite < 45:
            return "reject"
        return "watch_closely"
