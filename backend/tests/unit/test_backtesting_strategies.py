from datetime import date, timedelta

import pandas as pd

from app.services.backtesting.base import BacktestConfig
from app.services.backtesting.selector import StrategySelector
from app.services.backtesting.service import BacktestingService
from app.services.backtesting.strategies.mean_reversion_v1 import MeanReversionV1
from app.services.backtesting.strategies.quality_pullback_v2 import QualityPullbackV2
from app.services.backtesting.strategies.trend_compounder_v1 import TrendCompounderV1


def _row(**overrides):
    values = {
        "date": date(2026, 1, 2),
        "close": 100.0,
        "sma50": 105.0,
        "sma200": 90.0,
        "rsi": 35.0,
        "momentum_3m": 0.08,
        "momentum_6m": 0.12,
        "volatility_20d": 0.25,
    }
    values.update(overrides)
    return pd.Series(values)


def _df(rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(rows)


def test_quality_pullback_v2_exits_with_trailing_stop_not_fixed_take_profit() -> None:
    strategy = QualityPullbackV2()
    rows = [
        _row(date=date(2026, 1, 2), close=100.0, rsi=35.0).to_dict(),
        _row(date=date(2026, 1, 5), close=118.0, rsi=55.0, sma50=110.0).to_dict(),
        _row(date=date(2026, 1, 6), close=106.0, rsi=48.0, sma50=110.0).to_dict(),
    ]

    run = strategy.simulate(_df(rows), BacktestConfig(5.0, 10.0))

    assert len(run.trades) == 1
    assert run.trades[0]["exit_reason"] == "trailing_stop"
    assert run.trades[0]["gross_return"] > 0.05


def test_trend_compounder_holds_until_trend_break() -> None:
    strategy = TrendCompounderV1()
    rows = [
        _row(date=date(2026, 1, 2), close=100.0, sma50=95.0, sma200=90.0).to_dict(),
        _row(date=date(2026, 2, 2), close=125.0, sma50=110.0, sma200=92.0).to_dict(),
        _row(date=date(2026, 3, 2), close=88.0, sma50=105.0, sma200=90.0).to_dict(),
    ]

    run = strategy.simulate(_df(rows), BacktestConfig(5.0, 10.0))

    assert len(run.trades) == 1
    assert run.trades[0]["exit_reason"] == "sma200_trend_break"


def test_mean_reversion_uses_short_profit_exit() -> None:
    strategy = MeanReversionV1()
    rows = [
        _row(date=date(2026, 1, 2), close=100.0, rsi=25.0, momentum_6m=0.02).to_dict(),
        _row(date=date(2026, 1, 5), close=109.0, rsi=45.0, momentum_6m=0.03).to_dict(),
    ]

    run = strategy.simulate(_df(rows), BacktestConfig(5.0, 10.0))

    assert len(run.trades) == 1
    assert run.trades[0]["exit_reason"] == "mean_reversion_profit"


def test_selector_prefers_strong_trend_then_pullback_then_mean_reversion() -> None:
    selector = StrategySelector()

    trend = selector.select(_df([_row(close=120.0, sma50=110.0, sma200=90.0).to_dict()]))
    pullback = selector.select(_df([_row(close=100.0, sma50=98.0, sma200=90.0, rsi=40.0, momentum_3m=0.0).to_dict()]))
    reversion = selector.select(
        _df([_row(close=95.0, sma50=98.0, sma200=100.0, rsi=25.0, momentum_6m=0.02).to_dict()])
    )

    assert trend.strategy_name == "trend_compounder_v1"
    assert pullback.strategy_name == "quality_pullback_v2"
    assert reversion.strategy_name == "mean_reversion_v1"


def test_equal_weight_portfolio_rebalances_and_tracks_equity() -> None:
    service = BacktestingService.__new__(BacktestingService)
    dates = [date(2026, 1, 2) + timedelta(days=index) for index in range(35)]
    frames = {
        "AAA": pd.DataFrame({"date": dates, "close": [100 + index for index in range(35)]}),
        "BBB": pd.DataFrame({"date": dates, "close": [100 + (index * 0.5) for index in range(35)]}),
    }

    equity = service._simulate_equal_weight_portfolio(frames, "weekly")

    assert len(equity) == 35
    assert float(equity["equity"].iloc[-1]) > 1.0
    assert equity["date"].iloc[0] == dates[0]
