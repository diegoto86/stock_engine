import pandas as pd

from app.services.backtesting.base import BacktestConfig, StrategyRun, has_values, trade_record


class TrendCompounderV1:
    name = "trend_compounder_v1"

    def simulate(self, df: pd.DataFrame, config: BacktestConfig) -> StrategyRun:
        trades = []
        equity_rows = []
        in_trade = False
        equity = 1.0
        entry_equity = 1.0
        entry_price = 0.0
        entry_date = None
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
                exit_reason = self.exit_reason(row, close, peak_price)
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
            regime="strong_trend",
            reasoning=[
                "Trend compounder: enters when price and SMA50 are above SMA200 with positive 3m/6m momentum.",
                "Holds until trend break, momentum decay, or major drawdown from peak.",
            ],
        )

    def entry_signal(self, row: pd.Series) -> bool:
        if not has_values(row, ["close", "sma50", "sma200", "momentum_3m", "momentum_6m", "volatility_20d"]):
            return False
        return bool(
            row["close"] > row["sma200"]
            and row["sma50"] > row["sma200"]
            and row["momentum_3m"] > 0.05
            and row["momentum_6m"] > 0.08
            and row["volatility_20d"] <= 0.65
        )

    def exit_reason(self, row: pd.Series, close: float, peak_price: float) -> str | None:
        if has_values(row, ["sma200"]) and close < row["sma200"]:
            return "sma200_trend_break"
        if peak_price > 0 and close <= peak_price * 0.82:
            return "major_drawdown"
        if has_values(row, ["momentum_3m"]) and row["momentum_3m"] < -0.12:
            return "momentum_decay"
        return None
