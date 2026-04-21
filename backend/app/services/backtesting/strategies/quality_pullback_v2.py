import pandas as pd

from app.services.backtesting.base import BacktestConfig, StrategyRun, has_values, trade_record


class QualityPullbackV2:
    name = "quality_pullback_v2"

    def simulate(self, df: pd.DataFrame, config: BacktestConfig) -> StrategyRun:
        trades = []
        equity_rows = []
        in_trade = False
        equity = 1.0
        entry_equity = 1.0
        entry_price = 0.0
        entry_date = None
        entry_position = 0
        peak_price = 0.0

        last_position = len(df) - 1
        for position, (_, row) in enumerate(df.iterrows()):
            close = float(row["close"])
            current_equity = equity
            exited_this_bar = False
            if in_trade:
                peak_price = max(peak_price, close)
                current_equity = entry_equity * (close / entry_price)
                gross_return = (close / entry_price) - 1
                exit_reason = self.exit_reason(row, close, gross_return, peak_price, position - entry_position)
                if exit_reason:
                    equity = equity * (1 + config.net_return(gross_return))
                    current_equity = equity
                    trades.append(
                        trade_record(entry_date, row["date"], entry_price, close, exit_reason, gross_return, config)
                    )
                    in_trade = False
                    exited_this_bar = True

            if (
                not in_trade
                and not exited_this_bar
                and position < last_position
                and self.entry_signal(row)
            ):
                in_trade = True
                entry_price = close
                entry_date = row["date"]
                entry_position = position
                peak_price = close
                entry_equity = equity * (1 - config.one_way_cost)
                current_equity = entry_equity

            equity_rows.append({"date": row["date"], "equity": current_equity})

        if in_trade and entry_date is not None and equity_rows:
            final_row = df.iloc[-1]
            final_close = float(final_row["close"])
            gross_return = (final_close / entry_price) - 1
            equity = equity * (1 + config.net_return(gross_return))
            equity_rows[-1]["equity"] = equity
            trades.append(
                trade_record(entry_date, final_row["date"], entry_price, final_close, "end_of_data", gross_return, config)
            )

        return StrategyRun(
            strategy_name=self.name,
            trades=trades,
            daily_equity=pd.DataFrame(equity_rows),
            regime="stable_pullback",
            reasoning=[
                "Improved pullback: enters near SMA50 in an uptrend.",
                "Exits on stop, trailing giveback, or trend break instead of fixed take-profit.",
            ],
        )

    def entry_signal(self, row: pd.Series) -> bool:
        if not has_values(row, ["close", "sma50", "sma200", "rsi", "momentum_3m"]):
            return False
        close = float(row["close"])
        return bool(
            close > row["sma200"]
            and row["rsi"] < 45
            and close <= row["sma50"] * 1.05
            and row["momentum_3m"] >= -0.08
        )

    def exit_reason(
        self,
        row: pd.Series,
        close: float,
        gross_return: float,
        peak_price: float,
        bars_held: int,
    ) -> str | None:
        if gross_return <= -0.08:
            return "stop_loss"
        if peak_price > 0 and close <= peak_price * 0.90 and gross_return > 0.03:
            return "trailing_stop"
        if has_values(row, ["sma50", "sma200"]) and bars_held >= 10:
            if close < row["sma200"]:
                return "sma200_trend_break"
            if close < row["sma50"] * 0.94 and gross_return < 0:
                return "sma50_failed_pullback"
        if bars_held >= 90 and has_values(row, ["momentum_3m"]) and row["momentum_3m"] < -0.12:
            return "momentum_decay"
        return None
