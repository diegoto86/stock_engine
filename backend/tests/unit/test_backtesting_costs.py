from datetime import date
from types import SimpleNamespace

import pandas as pd

from app.services.backtesting.service import BacktestingService


def test_round_trip_cost_bps_includes_entry_and_exit() -> None:
    service = BacktestingService.__new__(BacktestingService)

    assert service._round_trip_cost_bps(commission_bps=5.0, slippage_bps=10.0) == 30.0


def test_net_return_subtracts_round_trip_costs() -> None:
    service = BacktestingService.__new__(BacktestingService)

    assert service._net_return(0.10, commission_bps=5.0, slippage_bps=10.0) == 0.097


def test_reliability_label_requires_trade_count_and_history_depth() -> None:
    service = BacktestingService.__new__(BacktestingService)

    assert service._reliability_label(3, 500) == "low_sample"
    assert service._reliability_label(20, 900) == "weak"
    assert service._reliability_label(50, 1200) == "useful"
    assert service._reliability_label(120, 2500) == "strong"


def test_max_drawdown_uses_daily_equity_curve() -> None:
    service = BacktestingService.__new__(BacktestingService)
    equity = pd.Series([1.0, 1.2, 0.9, 1.1])

    assert round(service._max_drawdown(equity), 4) == -0.25


def test_risk_metrics_return_none_for_flat_or_single_downside_series() -> None:
    service = BacktestingService.__new__(BacktestingService)

    assert service._sharpe(pd.Series([0.0, 0.0, 0.0])) is None
    assert service._sortino(pd.Series([0.01, -0.01, 0.02])) is None


def test_yearly_breakdown_returns_calendar_year_metrics() -> None:
    service = BacktestingService.__new__(BacktestingService)
    daily_equity = pd.DataFrame(
        [
            {"date": date(2025, 12, 31), "equity": 1.0},
            {"date": date(2026, 1, 2), "equity": 1.1},
            {"date": date(2026, 12, 31), "equity": 1.21},
        ]
    )

    yearly = service._yearly_breakdown(daily_equity)

    assert yearly[0]["year"] == 2025
    assert yearly[1]["year"] == 2026
    assert round(yearly[1]["return"], 4) == 0.1


def test_backtest_price_prefers_adjusted_close() -> None:
    service = BacktestingService.__new__(BacktestingService)

    assert service._backtest_price(SimpleNamespace(adjusted_close=98.0, close=100.0)) == 98.0
    assert service._backtest_price(SimpleNamespace(adjusted_close=None, close=100.0)) == 100.0


def test_filter_history_window_limits_rows_to_requested_period() -> None:
    service = BacktestingService.__new__(BacktestingService)
    df = pd.DataFrame(
        [
            {"date": date(2024, 1, 2), "close": 90.0},
            {"date": date(2025, 1, 2), "close": 100.0},
            {"date": date(2026, 1, 2), "close": 110.0},
        ]
    )

    filtered = service._filter_history_window(df, "1y")

    assert filtered["date"].tolist() == [date(2025, 1, 2), date(2026, 1, 2)]


def test_filter_history_window_leaves_max_history_unchanged() -> None:
    service = BacktestingService.__new__(BacktestingService)
    df = pd.DataFrame(
        [
            {"date": date(2024, 1, 2), "close": 90.0},
            {"date": date(2026, 1, 2), "close": 110.0},
        ]
    )

    filtered = service._filter_history_window(df, "max")

    assert filtered is df


def test_entry_signal_skips_missing_indicators() -> None:
    service = BacktestingService.__new__(BacktestingService)
    row = pd.Series({"close": 100.0, "sma50": 100.0, "sma200": 90.0, "rsi": pd.NA})

    assert service._quality_pullback_entry_signal(row) is False


def test_simulation_force_closes_open_trade_on_final_bar() -> None:
    service = BacktestingService.__new__(BacktestingService)
    df = pd.DataFrame(
        [
            {"date": date(2026, 1, 2), "close": 100.0, "sma50": 100.0, "sma200": 90.0, "rsi": 35.0},
            {"date": date(2026, 1, 5), "close": 105.0, "sma50": 101.0, "sma200": 90.0, "rsi": 50.0},
        ]
    )

    trades, daily_equity = service._simulate_quality_pullback(df, commission_bps=5.0, slippage_bps=10.0)

    assert len(trades) == 1
    assert trades[0]["exit_reason"] == "end_of_data"
    assert round(trades[0]["return"], 4) == 0.047
    assert round(float(daily_equity["equity"].iloc[-1]), 4) == 1.047


def test_simulation_does_not_open_new_trade_on_final_bar() -> None:
    service = BacktestingService.__new__(BacktestingService)
    df = pd.DataFrame(
        [
            {"date": date(2026, 1, 2), "close": 100.0, "sma50": 100.0, "sma200": 90.0, "rsi": 35.0},
        ]
    )

    trades, daily_equity = service._simulate_quality_pullback(df, commission_bps=5.0, slippage_bps=10.0)

    assert trades == []
    assert float(daily_equity["equity"].iloc[-1]) == 1.0


def test_simulation_does_not_reenter_on_exit_bar() -> None:
    service = BacktestingService.__new__(BacktestingService)
    df = pd.DataFrame(
        [
            {"date": date(2026, 1, 2), "close": 100.0, "sma50": 100.0, "sma200": 90.0, "rsi": 35.0},
            {"date": date(2026, 1, 5), "close": 115.0, "sma50": 112.0, "sma200": 90.0, "rsi": 35.0},
            {"date": date(2026, 1, 6), "close": 116.0, "sma50": 113.0, "sma200": 90.0, "rsi": 50.0},
        ]
    )

    trades, _ = service._simulate_quality_pullback(df, commission_bps=5.0, slippage_bps=10.0)

    assert len(trades) == 1
    assert trades[0]["exit_reason"] == "take_profit"
