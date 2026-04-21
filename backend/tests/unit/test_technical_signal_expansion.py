from types import SimpleNamespace

import pandas as pd

from app.services.scoring.service import ScoringService
from app.services.technicals.service import _period_return


def _technical(**overrides: float | bool | None) -> SimpleNamespace:
    values = {
        "price_above_sma200": True,
        "rsi_14_daily": 45.0,
        "distance_to_sma50": 0.02,
        "drawdown_3m": -0.08,
        "relative_volume": 1.0,
        "momentum_1m": None,
        "momentum_3m": None,
        "momentum_6m": None,
        "volatility_20d": None,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_period_return_uses_latest_close_against_prior_window() -> None:
    series = pd.Series([100.0, 105.0, 110.0, 121.0])

    assert _period_return(series, 2) == 0.15238095238095228


def test_technical_score_rewards_constructive_momentum_and_manageable_volatility() -> None:
    service = ScoringService.__new__(ScoringService)

    score, reasons = service._technical_score(
        _technical(
            momentum_1m=0.04,
            momentum_3m=0.12,
            momentum_6m=0.18,
            volatility_20d=0.24,
        )
    )

    assert score == 100.0
    assert "Constructive 3m momentum 12.0%" in reasons
    assert "Manageable 20d volatility 24.0%" in reasons


def test_technical_score_penalizes_weak_momentum_and_high_volatility() -> None:
    service = ScoringService.__new__(ScoringService)

    score, reasons = service._technical_score(
        _technical(
            price_above_sma200=False,
            rsi_14_daily=80.0,
            distance_to_sma50=0.20,
            drawdown_3m=-0.40,
            momentum_1m=-0.12,
            momentum_3m=-0.18,
            momentum_6m=-0.25,
            volatility_20d=0.82,
        )
    )

    assert score == 0.0
    assert "Weak 3m momentum -18.0%" in reasons
    assert "High 20d volatility 82.0%" in reasons
