from datetime import datetime, timezone

import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import settings
from app.repositories import MarketRepository
from app.services.market_data.service import MarketDataService

DEFAULT_COMMISSION_BPS = 5.0
DEFAULT_SLIPPAGE_BPS = 10.0
MINIMUM_BACKTEST_BARS = 220
TAKE_PROFIT_PCT = 0.15
STOP_LOSS_PCT = -0.08
EXIT_RSI = 62
SIMULATION_VERSION = "adjusted_close_final_exit_v1"


class BacktestingService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = MarketRepository(db)

    def run_for_symbol(
        self,
        symbol: str,
        commission_bps: float = DEFAULT_COMMISSION_BPS,
        slippage_bps: float = DEFAULT_SLIPPAGE_BPS,
        history_period: str | None = None,
    ) -> dict:
        ticker = self.repo.get_ticker(symbol) or self.repo.upsert_ticker(symbol)
        requested_history_period = history_period or settings.default_history_period
        if history_period:
            MarketDataService(self.db).refresh_symbol(ticker.symbol, period=history_period)
            self.db.flush()
        bars = self.repo.get_daily_bars(ticker.id)
        if len(bars) < MINIMUM_BACKTEST_BARS:
            return {"symbol": ticker.symbol, "status": "insufficient_data"}

        df = pd.DataFrame([{"date": b.date, "close": self._backtest_price(b)} for b in bars]).dropna()
        df = self._filter_history_window(df, requested_history_period)
        if len(df) < MINIMUM_BACKTEST_BARS:
            return {
                "symbol": ticker.symbol,
                "status": "insufficient_data",
                "history_period": requested_history_period,
                "bar_count": len(df),
            }
        df["sma50"] = df["close"].rolling(50).mean()
        df["sma200"] = df["close"].rolling(200).mean()
        df["rsi"] = self._rsi(df["close"])
        trades, daily_equity = self._simulate_quality_pullback(df, commission_bps, slippage_bps)

        returns = [trade["return"] for trade in trades]
        gross_returns = [trade["gross_return"] for trade in trades]
        total_return = float(pd.Series([(1 + r) for r in returns]).prod() - 1) if returns else 0.0
        win_rate = float(sum(1 for r in returns if r > 0) / len(returns)) if returns else 0.0
        max_drawdown = self._max_drawdown(daily_equity["equity"])
        years = max((df["date"].iloc[-1] - df["date"].iloc[0]).days / 365.25, 1 / 365.25)
        annualized_return = float((1 + total_return) ** (1 / years) - 1)
        buy_hold_return = float((df["close"].iloc[-1] / df["close"].iloc[0]) - 1)
        buy_hold_annualized = float((1 + buy_hold_return) ** (1 / years) - 1)
        benchmark_delta = total_return - buy_hold_return
        gains = sum(r for r in returns if r > 0)
        losses = abs(sum(r for r in returns if r < 0))
        profit_factor = None if losses == 0 else float(gains / losses)
        avg_win = float(pd.Series([r for r in returns if r > 0]).mean()) if any(r > 0 for r in returns) else 0.0
        avg_loss = float(pd.Series([r for r in returns if r < 0]).mean()) if any(r < 0 for r in returns) else 0.0
        expectancy = self._expectancy(win_rate, avg_win, avg_loss)
        exposure_days = sum(
            (datetime.fromisoformat(t["exit_date"]) - datetime.fromisoformat(t["entry_date"])).days
            for t in trades
        )
        exposure_pct = float(exposure_days / max((df["date"].iloc[-1] - df["date"].iloc[0]).days, 1))
        daily_returns = daily_equity["equity"].pct_change().dropna()
        sharpe = self._sharpe(daily_returns)
        sortino = self._sortino(daily_returns)
        calmar = None if max_drawdown == 0 else float(annualized_return / abs(max_drawdown))
        largest_win = max(returns) if returns else 0.0
        largest_loss = min(returns) if returns else 0.0
        reliability = self._reliability_label(len(trades), len(df))
        yearly = self._yearly_breakdown(daily_equity)
        avg_trade_return_ci = self._bootstrap_mean_ci(returns)
        avg_duration = (
            float(
                pd.Series(
                    [
                        (datetime.fromisoformat(t["exit_date"]) - datetime.fromisoformat(t["entry_date"])).days
                        for t in trades
                    ]
                ).mean()
            )
            if trades
            else 0.0
        )
        run = self.repo.create_backtest_run(ticker.id, "quality_pullback_v1", datetime.now(timezone.utc))
        result = self.repo.create_backtest_result(
            run.id,
            {
                "total_return": total_return,
                "win_rate": win_rate,
                "max_drawdown": max_drawdown,
                "trade_count": len(trades),
                "average_trade_duration": avg_duration,
                "details": {
                    "commission_bps": commission_bps,
                    "slippage_bps": slippage_bps,
                    "round_trip_cost_bps": self._round_trip_cost_bps(commission_bps, slippage_bps),
                    "simulation_version": SIMULATION_VERSION,
                    "history_period": requested_history_period,
                    "price_basis": "adjusted_close_with_close_fallback",
                    "annualized_return": annualized_return,
                    "buy_hold_return": buy_hold_return,
                    "buy_hold_annualized": buy_hold_annualized,
                    "benchmark_delta": benchmark_delta,
                    "profit_factor": profit_factor,
                    "average_win": avg_win,
                    "average_loss": avg_loss,
                    "expectancy": expectancy,
                    "exposure_pct": exposure_pct,
                    "sharpe": sharpe,
                    "sortino": sortino,
                    "calmar": calmar,
                    "largest_win": largest_win,
                    "largest_loss": largest_loss,
                    "reliability": reliability,
                    "bar_count": len(df),
                    "history_years": years,
                    "avg_trade_return_ci": avg_trade_return_ci,
                    "yearly": yearly,
                    "gross_returns": gross_returns[-25:],
                    "trades": trades[-25:],
                },
            },
        )
        self.db.commit()
        return {
            "run_id": run.id,
            "symbol": ticker.symbol,
            "total_return": result.total_return,
            "win_rate": result.win_rate,
            "max_drawdown": result.max_drawdown,
            "trade_count": result.trade_count,
            "average_trade_duration": result.average_trade_duration,
            "commission_bps": commission_bps,
            "slippage_bps": slippage_bps,
            "details": result.details,
        }

    def run_comparison(
        self,
        symbols: list[str] | None = None,
        limit: int = 25,
        commission_bps: float = DEFAULT_COMMISSION_BPS,
        slippage_bps: float = DEFAULT_SLIPPAGE_BPS,
        history_period: str | None = None,
    ) -> dict:
        tickers = (
            [self.repo.upsert_ticker(symbol) for symbol in symbols]
            if symbols
            else self.repo.list_tickers(limit=limit)
        )
        results = [
            self.run_for_symbol(
                ticker.symbol,
                commission_bps=commission_bps,
                slippage_bps=slippage_bps,
                history_period=history_period,
            )
            for ticker in tickers[:limit]
        ]
        comparable = [item for item in results if item.get("status") != "insufficient_data"]
        comparable.sort(
            key=lambda item: (item.get("details") or {}).get("benchmark_delta", item.get("total_return") or 0),
            reverse=True,
        )
        return {"compared": len(results), "items": comparable}

    def list_results(self) -> list[dict]:
        rows = self.repo.list_backtest_results()
        return [
            {
                "run_id": run.id,
                "symbol": ticker.symbol if ticker else None,
                "strategy_name": run.strategy_name,
                "total_return": result.total_return,
                "win_rate": result.win_rate,
                "max_drawdown": result.max_drawdown,
                "trade_count": result.trade_count,
                "average_trade_duration": result.average_trade_duration,
                "details": result.details,
            }
            for run, result, ticker in rows
        ]

    def _rsi(self, series: pd.Series, period: int = 14) -> pd.Series:
        delta = series.diff()
        gain = delta.clip(lower=0).rolling(period).mean()
        loss = (-delta.clip(upper=0)).rolling(period).mean()
        rs = gain / loss.replace(0, pd.NA)
        return 100 - (100 / (1 + rs))

    def _net_return(self, gross_return: float, commission_bps: float, slippage_bps: float) -> float:
        return gross_return - (self._round_trip_cost_bps(commission_bps, slippage_bps) / 10_000)

    def _round_trip_cost_bps(self, commission_bps: float, slippage_bps: float) -> float:
        return 2 * (commission_bps + slippage_bps)

    def _simulate_quality_pullback(
        self,
        df: pd.DataFrame,
        commission_bps: float,
        slippage_bps: float,
    ) -> tuple[list[dict], pd.DataFrame]:
        trades = []
        equity_rows = []
        in_trade = False
        equity = 1.0
        entry_equity = 1.0
        entry_price = 0.0
        entry_date = None
        one_way_cost = (commission_bps + slippage_bps) / 10_000

        last_position = len(df) - 1
        for position, (_, row) in enumerate(df.iterrows()):
            close = float(row["close"])
            current_equity = equity
            exited_this_bar = False
            if in_trade:
                current_equity = entry_equity * (close / entry_price)
                gross_return = (close / entry_price) - 1
                net_return = self._net_return(gross_return, commission_bps, slippage_bps)
                exit_reason = self._quality_pullback_exit_reason(gross_return, row["rsi"])
                exit_signal = exit_reason is not None
                if exit_signal:
                    equity = equity * (1 + net_return)
                    current_equity = equity
                    trades.append(
                        {
                            "entry_date": entry_date.isoformat(),
                            "exit_date": row["date"].isoformat(),
                            "entry_price": entry_price,
                            "exit_price": close,
                            "exit_reason": exit_reason,
                            "gross_return": gross_return,
                            "return": net_return,
                            "cost_bps": self._round_trip_cost_bps(commission_bps, slippage_bps),
                        }
                    )
                    in_trade = False
                    exited_this_bar = True

            if (
                not in_trade
                and not exited_this_bar
                and position < last_position
                and self._quality_pullback_entry_signal(row)
            ):
                in_trade = True
                entry_price = close
                entry_date = row["date"]
                entry_equity = equity * (1 - one_way_cost)
                current_equity = entry_equity

            equity_rows.append({"date": row["date"], "equity": current_equity})

        if in_trade and entry_date is not None and equity_rows:
            final_row = df.iloc[-1]
            final_close = float(final_row["close"])
            gross_return = (final_close / entry_price) - 1
            net_return = self._net_return(gross_return, commission_bps, slippage_bps)
            equity = equity * (1 + net_return)
            equity_rows[-1]["equity"] = equity
            trades.append(
                {
                    "entry_date": entry_date.isoformat(),
                    "exit_date": final_row["date"].isoformat(),
                    "entry_price": entry_price,
                    "exit_price": final_close,
                    "exit_reason": "end_of_data",
                    "gross_return": gross_return,
                    "return": net_return,
                    "cost_bps": self._round_trip_cost_bps(commission_bps, slippage_bps),
                }
            )

        return trades, pd.DataFrame(equity_rows)

    def _backtest_price(self, bar: object) -> float | None:
        adjusted_close = getattr(bar, "adjusted_close", None)
        if adjusted_close is not None:
            return float(adjusted_close)
        close = getattr(bar, "close", None)
        return float(close) if close is not None else None

    def _filter_history_window(self, df: pd.DataFrame, period: str | None) -> pd.DataFrame:
        if df.empty or not period or period.lower() == "max":
            return df

        normalized = period.strip().lower()
        latest_date = pd.to_datetime(df["date"].max())
        cutoff = None
        if normalized == "ytd":
            cutoff = pd.Timestamp(year=latest_date.year, month=1, day=1)
        elif normalized.endswith("mo") and normalized[:-2].isdigit():
            cutoff = latest_date - pd.DateOffset(months=int(normalized[:-2]))
        elif normalized.endswith("y") and normalized[:-1].isdigit():
            cutoff = latest_date - pd.DateOffset(years=int(normalized[:-1]))
        elif normalized.endswith("d") and normalized[:-1].isdigit():
            cutoff = latest_date - pd.DateOffset(days=int(normalized[:-1]))

        if cutoff is None:
            return df
        return df[pd.to_datetime(df["date"]) >= cutoff].copy()

    def _quality_pullback_exit_reason(self, gross_return: float, rsi: float | None) -> str | None:
        if gross_return >= TAKE_PROFIT_PCT:
            return "take_profit"
        if gross_return <= STOP_LOSS_PCT:
            return "stop_loss"
        if rsi is not None and not pd.isna(rsi) and float(rsi) > EXIT_RSI:
            return "rsi_recovery"
        return None

    def _quality_pullback_entry_signal(self, row: pd.Series) -> bool:
        close = row["close"]
        sma50 = row["sma50"]
        sma200 = row["sma200"]
        rsi = row["rsi"]
        if any(pd.isna(value) for value in [close, sma50, sma200, rsi]):
            return False
        return bool(close > sma200 and rsi < 40 and close <= sma50 * 1.03)

    def _max_drawdown(self, equity: pd.Series) -> float:
        if equity.empty:
            return 0.0
        return float(((equity / equity.cummax()) - 1).min())

    def _sharpe(self, daily_returns: pd.Series) -> float | None:
        if daily_returns.empty or daily_returns.std() == 0:
            return None
        return float((daily_returns.mean() / daily_returns.std()) * (252 ** 0.5))

    def _sortino(self, daily_returns: pd.Series) -> float | None:
        downside = daily_returns[daily_returns < 0]
        if daily_returns.empty or downside.std() == 0:
            return None
        return float((daily_returns.mean() / downside.std()) * (252 ** 0.5))

    def _expectancy(self, win_rate: float, average_win: float, average_loss: float) -> float:
        loss_rate = 1 - win_rate
        return float((win_rate * average_win) + (loss_rate * average_loss))

    def _reliability_label(self, trade_count: int, bar_count: int) -> str:
        if trade_count < 10 or bar_count < 756:
            return "low_sample"
        if trade_count < 30:
            return "weak"
        if trade_count < 100:
            return "useful"
        return "strong"

    def _yearly_breakdown(self, daily_equity: pd.DataFrame) -> list[dict]:
        if daily_equity.empty:
            return []
        work = daily_equity.copy()
        work["year"] = pd.to_datetime(work["date"]).dt.year
        rows = []
        for year, group in work.groupby("year"):
            start = float(group["equity"].iloc[0])
            end = float(group["equity"].iloc[-1])
            rows.append(
                {
                    "year": int(year),
                    "return": (end / start) - 1 if start else 0.0,
                    "max_drawdown": self._max_drawdown(group["equity"]),
                }
            )
        return rows

    def _bootstrap_mean_ci(self, returns: list[float]) -> dict | None:
        if len(returns) < 10:
            return None
        samples = []
        series = pd.Series(returns)
        for index in range(500):
            sample = series.sample(n=len(series), replace=True, random_state=index)
            samples.append(float(sample.mean()))
        quantiles = pd.Series(samples).quantile([0.05, 0.95])
        return {"low": float(quantiles.iloc[0]), "high": float(quantiles.iloc[1])}
