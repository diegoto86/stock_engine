from datetime import timedelta

from sqlalchemy.orm import Session

from app.repositories import MarketRepository

DEFAULT_HORIZONS = (5, 20, 60)


class OutcomeService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = MarketRepository(db)

    def refresh(self, horizons: list[int] | None = None, limit: int | None = 500) -> dict:
        horizons = horizons or list(DEFAULT_HORIZONS)
        snapshots = self.repo.list_score_snapshots(limit=limit)
        inserted = 0
        pending = 0
        items = []
        for ticker, score in snapshots:
            bars = self.repo.get_daily_bars(ticker.id)
            for horizon in horizons:
                outcome = self._build_outcome(ticker.id, score, bars, horizon)
                if not outcome:
                    pending += 1
                    continue
                self.repo.upsert_signal_outcome(outcome)
                inserted += 1
                items.append({"symbol": ticker.symbol, "signal_date": score.snapshot_date, "horizon_days": horizon})
        self.db.commit()
        return {"status": "ok", "upserted": inserted, "pending": pending, "items": items[:50]}

    def list_outcomes(self, limit: int = 100) -> list[dict]:
        return [
            {
                "symbol": ticker.symbol,
                "signal_date": outcome.signal_date,
                "horizon_days": outcome.horizon_days,
                "entry_date": outcome.entry_date,
                "exit_date": outcome.exit_date,
                "entry_price": outcome.entry_price,
                "exit_price": outcome.exit_price,
                "forward_return": outcome.forward_return,
                "composite_score": outcome.composite_score,
                "action_label": outcome.action_label,
                "details": outcome.details,
            }
            for ticker, outcome in self.repo.list_signal_outcomes(limit=limit)
        ]

    def _build_outcome(self, ticker_id: int, score: object, bars: list, horizon_days: int) -> dict | None:
        entry_bar = self._first_bar_on_or_after(bars, score.snapshot_date)
        exit_bar = self._first_bar_on_or_after(bars, score.snapshot_date + timedelta(days=horizon_days))
        if not entry_bar or not exit_bar:
            return None
        entry_price = entry_bar.adjusted_close or entry_bar.close
        exit_price = exit_bar.adjusted_close or exit_bar.close
        if not entry_price or not exit_price or entry_price <= 0:
            return None
        forward_return = round((exit_price / entry_price) - 1, 6)
        return {
            "ticker_id": ticker_id,
            "score_snapshot_id": getattr(score, "id", None),
            "signal_date": score.snapshot_date,
            "horizon_days": horizon_days,
            "entry_date": entry_bar.date,
            "exit_date": exit_bar.date,
            "entry_price": float(entry_price),
            "exit_price": float(exit_price),
            "forward_return": forward_return,
            "composite_score": score.composite_score,
            "action_label": score.action_label,
            "details": {
                "fundamental_score": score.fundamental_score,
                "technical_score": score.technical_score,
                "context_score": score.context_score,
            },
        }

    def _first_bar_on_or_after(self, bars: list, target_date):
        for bar in sorted(bars, key=lambda item: item.date):
            if bar.date >= target_date:
                return bar
        return None
