from types import SimpleNamespace

from app.services.trade_plan.service import TradePlanService


def test_trade_plan_uses_technical_support_and_targets() -> None:
    score = SimpleNamespace(
        action_label="buy_now",
        fundamental_score=82.0,
        technical_score=88.0,
        context_score=70.0,
    )
    technical = SimpleNamespace(
        close=100.0,
        sma_20=98.0,
        sma_50=94.0,
        price_above_sma200=True,
        volatility_20d=0.24,
        momentum_3m=0.12,
        momentum_6m=0.18,
    )

    plan = TradePlanService().build_plan(score, technical)

    assert plan is not None
    assert plan["entry_low"] < plan["entry_high"] <= 101.5
    assert plan["exit_low"] > plan["entry_high"]
    assert plan["exit_high"] > plan["exit_low"]


def test_trade_plan_caps_exit_near_recent_resistance_without_breakout() -> None:
    score = SimpleNamespace(
        action_label="buy_now",
        fundamental_score=95.0,
        technical_score=95.0,
        context_score=70.0,
    )
    technical = SimpleNamespace(
        close=343.0,
        sma_20=349.0,
        sma_50=362.0,
        price_above_sma200=True,
        volatility_20d=0.24,
        momentum_3m=0.12,
        momentum_6m=0.18,
    )
    bars = [
        SimpleNamespace(high=340.0, low=320.0, close=330.0),
        SimpleNamespace(high=390.0, low=338.0, close=343.0),
    ]

    plan = TradePlanService().build_plan(score, technical, bars)

    assert plan is not None
    assert 376.0 <= plan["exit_low"] <= 382.0
    assert 394.0 <= plan["exit_high"] <= 398.0
    assert "capped near recent resistance" in plan["basis"]


def test_trade_plan_skips_rejects_and_risky_drops() -> None:
    technical = SimpleNamespace(close=100.0)

    assert TradePlanService().build_plan(SimpleNamespace(action_label="reject"), technical) is None
    assert TradePlanService().build_plan(SimpleNamespace(action_label="risky_drop"), technical) is None
