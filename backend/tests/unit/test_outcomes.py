from datetime import date
from types import SimpleNamespace

from app.services.outcomes.service import OutcomeService


def _bar(day: date, adjusted_close: float):
    return SimpleNamespace(date=day, adjusted_close=adjusted_close, close=adjusted_close)


def test_build_outcome_uses_first_bar_on_or_after_horizon() -> None:
    service = OutcomeService.__new__(OutcomeService)
    score = SimpleNamespace(
        id=10,
        snapshot_date=date(2026, 1, 2),
        composite_score=75.0,
        action_label="buy_now",
        fundamental_score=80.0,
        technical_score=70.0,
        context_score=85.0,
    )
    bars = [
        _bar(date(2026, 1, 2), 100.0),
        _bar(date(2026, 1, 8), 108.0),
        _bar(date(2026, 1, 9), 110.0),
    ]

    outcome = service._build_outcome(1, score, bars, horizon_days=5)

    assert outcome["signal_date"] == date(2026, 1, 2)
    assert outcome["entry_date"] == date(2026, 1, 2)
    assert outcome["exit_date"] == date(2026, 1, 8)
    assert outcome["forward_return"] == 0.08
    assert outcome["details"]["context_score"] == 85.0


def test_build_outcome_returns_none_when_future_bar_missing() -> None:
    service = OutcomeService.__new__(OutcomeService)
    score = SimpleNamespace(snapshot_date=date(2026, 1, 2))

    assert service._build_outcome(1, score, [_bar(date(2026, 1, 2), 100.0)], horizon_days=20) is None
