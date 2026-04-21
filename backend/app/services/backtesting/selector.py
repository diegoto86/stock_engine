from dataclasses import dataclass

import pandas as pd


@dataclass
class StrategySelection:
    strategy_name: str | None
    regime: str
    reasoning: list[str]


class StrategySelector:
    def select(self, df: pd.DataFrame) -> StrategySelection:
        latest = self._latest_valid_row(df)
        if latest is None:
            return StrategySelection(None, "unknown", ["Insufficient indicator data for strategy selection."])
        return self.select_row(latest)

    def select_row(self, latest: pd.Series) -> StrategySelection:
        required = ["close", "sma50", "sma200", "rsi", "momentum_3m", "momentum_6m", "volatility_20d"]
        if any(pd.isna(latest[column]) for column in required):
            return StrategySelection(None, "unknown", ["Insufficient indicator data for strategy selection."])

        close = float(latest["close"])
        above_sma200 = close > latest["sma200"]
        strong_trend = (
            above_sma200
            and latest["sma50"] > latest["sma200"]
            and latest["momentum_3m"] > 0.05
            and latest["momentum_6m"] > 0.08
            and latest["volatility_20d"] <= 0.65
        )
        if strong_trend:
            return StrategySelection(
                "trend_compounder_v1",
                "strong_trend",
                ["Price/SMA structure and 3m/6m momentum favor trend following."],
            )

        stable_pullback = (
            above_sma200
            and latest["rsi"] < 45
            and close <= latest["sma50"] * 1.05
            and latest["momentum_3m"] >= -0.08
        )
        if stable_pullback:
            return StrategySelection(
                "quality_pullback_v2",
                "stable_pullback",
                ["Uptrend remains intact while price is pulling back near SMA50."],
            )

        sideways = (
            latest["rsi"] < 30
            and close > latest["sma200"] * 0.92
            and abs(latest["momentum_6m"]) < 0.15
            and latest["volatility_20d"] <= 0.70
        )
        if sideways:
            return StrategySelection(
                "mean_reversion_v1",
                "sideways_oversold",
                ["Oversold RSI with muted 6m momentum favors short-term mean reversion."],
            )

        return StrategySelection(None, "no_trade", ["No deterministic strategy rule matched the latest regime."])

    def _latest_valid_row(self, df: pd.DataFrame) -> pd.Series | None:
        required = ["close", "sma50", "sma200", "rsi", "momentum_3m", "momentum_6m", "volatility_20d"]
        valid = df.dropna(subset=required)
        if valid.empty:
            return None
        return valid.iloc[-1]
