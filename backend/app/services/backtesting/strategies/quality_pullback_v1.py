import pandas as pd

from app.services.backtesting.base import BacktestConfig, StrategyRun, has_values, trade_record

TAKE_PROFIT_PCT = 0.15
STOP_LOSS_PCT = -0.08
EXIT_RSI = 62


class QualityPullbackV1:
    name = "quality_pullback_v1"

    def simulate(self, df: pd.DataFrame, config: BacktestConfig) -> StrategyRun:
        trades = []
        equity_rows = []
        in_trade = False
        equity = 1.0
        entry_equity = 1.0
        entry_price = 0.0
        entry_date = None

        last_position = len(df) - 1
        for position, (_, row) in enumerate(df.iterrows()):
            close = float(row["close"])
            current_equity = equity
            exited_this_bar = False
            if in_trade:
                current_equity = entry_equity * (close / entry_price)
                gross_return = (close / entry_price) - 1
                exit_reason = self.exit_reason(gross_return, row["rsi"])
                if exit_reason is not None:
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
            regime="pullback",
            reasoning=["Legacy pullback: above SMA200, RSI below 40, price near SMA50."],
        )

    def exit_reason(self, gross_return: float, rsi: float | None) -> str | None:
        if gross_return >= TAKE_PROFIT_PCT:
            return "take_profit"
        if gross_return <= STOP_LOSS_PCT:
            return "stop_loss"
        if rsi is not None and not pd.isna(rsi) and float(rsi) > EXIT_RSI:
            return "rsi_recovery"
        return None

    def entry_signal(self, row: pd.Series) -> bool:
        if not has_values(row, ["close", "sma50", "sma200", "rsi"]):
            return False
        return bool(row["close"] > row["sma200"] and row["rsi"] < 40 and row["close"] <= row["sma50"] * 1.03)
