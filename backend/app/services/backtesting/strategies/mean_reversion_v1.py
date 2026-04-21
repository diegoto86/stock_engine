import pandas as pd

from app.services.backtesting.base import BacktestConfig, StrategyRun, has_values, trade_record


class MeanReversionV1:
    name = "mean_reversion_v1"

    def simulate(self, df: pd.DataFrame, config: BacktestConfig) -> StrategyRun:
        trades = []
        equity_rows = []
        in_trade = False
        equity = 1.0
        entry_equity = 1.0
        entry_price = 0.0
        entry_date = None
        entry_position = 0

        last_position = len(df) - 1
        for position, (_, row) in enumerate(df.iterrows()):
            close = float(row["close"])
            current_equity = equity
            exited_this_bar = False
            if in_trade:
                current_equity = entry_equity * (close / entry_price)
                gross_return = (close / entry_price) - 1
                exit_reason = self.exit_reason(row, gross_return, position - entry_position)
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
            regime="sideways_oversold",
            reasoning=[
                "Mean reversion: enters oversold conditions in non-extreme volatility.",
                "Uses short holding period with tighter profit and loss exits.",
            ],
        )

    def entry_signal(self, row: pd.Series) -> bool:
        if not has_values(row, ["close", "sma200", "rsi", "momentum_6m", "volatility_20d"]):
            return False
        return bool(
            row["rsi"] < 30
            and row["close"] > row["sma200"] * 0.92
            and abs(row["momentum_6m"]) < 0.15
            and row["volatility_20d"] <= 0.70
        )

    def exit_reason(self, row: pd.Series, gross_return: float, bars_held: int) -> str | None:
        if gross_return >= 0.08:
            return "mean_reversion_profit"
        if gross_return <= -0.05:
            return "mean_reversion_stop"
        if has_values(row, ["rsi"]) and row["rsi"] > 50:
            return "rsi_normalized"
        if bars_held >= 15:
            return "max_hold"
        return None
