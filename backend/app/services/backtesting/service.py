from datetime import datetime, timezone

import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import settings
from app.repositories import MarketRepository
from app.services.backtesting.base import BacktestConfig, StrategyRun, trade_record
from app.services.backtesting.registry import StrategyRegistry
from app.services.backtesting.selector import StrategySelector
from app.services.backtesting.strategies.mean_reversion_v1 import MeanReversionV1
from app.services.backtesting.strategies.quality_pullback_v1 import (
    EXIT_RSI,
    STOP_LOSS_PCT,
    TAKE_PROFIT_PCT,
    QualityPullbackV1,
)
from app.services.backtesting.strategies.quality_pullback_v2 import QualityPullbackV2
from app.services.backtesting.strategies.trend_compounder_v1 import TrendCompounderV1
from app.services.market_data.service import MarketDataService

DEFAULT_COMMISSION_BPS = 5.0
DEFAULT_SLIPPAGE_BPS = 10.0
MINIMUM_BACKTEST_BARS = 220
SIMULATION_VERSION = "multi_strategy_framework_v1"
LEGACY_SIMULATION_VERSION = "adjusted_close_final_exit_v1"


class BacktestingService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = MarketRepository(db)
        self.registry = StrategyRegistry()
        self.selector = StrategySelector()

    def run_for_symbol(
        self,
        symbol: str,
        commission_bps: float = DEFAULT_COMMISSION_BPS,
        slippage_bps: float = DEFAULT_SLIPPAGE_BPS,
        history_period: str | None = None,
        strategy_name: str | None = None,
        mode: str = "single",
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
        df = self._add_indicators(df)
        strategy_run = self._run_strategy(df, commission_bps, slippage_bps, strategy_name, mode)
        metrics = self._metrics_from_run(df, strategy_run, commission_bps, slippage_bps, requested_history_period)
        run = self.repo.create_backtest_run(ticker.id, strategy_run.strategy_name, datetime.now(timezone.utc))
        result = self.repo.create_backtest_result(
            run.id,
            {
                "total_return": metrics["total_return"],
                "win_rate": metrics["win_rate"],
                "max_drawdown": metrics["max_drawdown"],
                "trade_count": len(strategy_run.trades),
                "average_trade_duration": metrics["average_trade_duration"],
                "details": metrics["details"],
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
            "strategy_name": run.strategy_name,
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
        strategy_name: str | None = None,
        mode: str = "single",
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
                strategy_name=strategy_name,
                mode=mode,
            )
            for ticker in tickers[:limit]
        ]
        comparable = [item for item in results if item.get("status") != "insufficient_data"]
        comparable.sort(
            key=lambda item: (item.get("details") or {}).get("benchmark_delta", item.get("total_return") or 0),
            reverse=True,
        )
        return {"compared": len(results), "items": comparable}

    def run_portfolio(
        self,
        top_n: int = 10,
        rebalance: str = "monthly",
        history_period: str | None = None,
        benchmark_symbol: str = "SPY",
    ) -> dict:
        opportunities = self.repo.list_latest_scores(limit=top_n)
        symbols = [ticker.symbol for ticker, _ in opportunities]
        if not symbols:
            return {"status": "insufficient_data", "reason": "No scored opportunities found."}

        requested_history_period = history_period or settings.default_history_period
        price_frames = {
            symbol: self._price_frame_for_symbol(symbol, requested_history_period)
            for symbol in symbols
        }
        price_frames = {symbol: frame for symbol, frame in price_frames.items() if len(frame) >= MINIMUM_BACKTEST_BARS}
        if not price_frames:
            return {"status": "insufficient_data", "reason": "No selected symbols have enough price history."}

        equity_curve = self._simulate_equal_weight_portfolio(price_frames, rebalance)
        total_return = float(equity_curve["equity"].iloc[-1] - 1) if not equity_curve.empty else 0.0
        max_drawdown = self._max_drawdown(equity_curve["equity"]) if not equity_curve.empty else 0.0
        daily_returns = equity_curve["equity"].pct_change().dropna()
        years = max((equity_curve["date"].iloc[-1] - equity_curve["date"].iloc[0]).days / 365.25, 1 / 365.25)
        annualized_return = float((1 + total_return) ** (1 / years) - 1)
        benchmark = self._benchmark_result(benchmark_symbol, requested_history_period, equity_curve)
        benchmark_delta = None if benchmark["total_return"] is None else total_return - benchmark["total_return"]
        run = self.repo.create_backtest_run(None, "portfolio_equal_weight_v1", datetime.now(timezone.utc))
        result = self.repo.create_backtest_result(
            run.id,
            {
                "total_return": total_return,
                "win_rate": None,
                "max_drawdown": max_drawdown,
                "trade_count": len(price_frames),
                "average_trade_duration": None,
                "details": {
                    "simulation_version": SIMULATION_VERSION,
                    "portfolio_mode": "top_n_equal_weight",
                    "rebalance": rebalance,
                    "history_period": requested_history_period,
                    "symbols": sorted(price_frames),
                    "selected_symbols": symbols,
                    "annualized_return": annualized_return,
                    "benchmark_symbol": benchmark_symbol,
                    "benchmark_return": benchmark["total_return"],
                    "benchmark_delta": benchmark_delta,
                    "sharpe": self._sharpe(daily_returns),
                    "sortino": self._sortino(daily_returns),
                    "calmar": None if max_drawdown == 0 else float(annualized_return / abs(max_drawdown)),
                    "bar_count": len(equity_curve),
                    "history_years": years,
                    "yearly": self._yearly_breakdown(equity_curve),
                    "equity_curve": self._json_equity_curve(equity_curve),
                },
            },
        )
        self.db.commit()
        return {
            "run_id": run.id,
            "strategy_name": run.strategy_name,
            "total_return": result.total_return,
            "max_drawdown": result.max_drawdown,
            "trade_count": result.trade_count,
            "details": result.details,
        }

    def list_results(self, limit: int = 100) -> list[dict]:
        rows = self.repo.list_backtest_results(limit=limit)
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
        config = BacktestConfig(commission_bps=commission_bps, slippage_bps=slippage_bps)
        run = QualityPullbackV1().simulate(df, config)
        return run.trades, run.daily_equity

    def _add_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df["sma50"] = df["close"].rolling(50).mean()
        df["sma200"] = df["close"].rolling(200).mean()
        df["rsi"] = self._rsi(df["close"])
        df["momentum_1m"] = df["close"].pct_change(21)
        df["momentum_3m"] = df["close"].pct_change(63)
        df["momentum_6m"] = df["close"].pct_change(126)
        df["volatility_20d"] = df["close"].pct_change().rolling(20).std() * (252 ** 0.5)
        return df

    def _run_strategy(
        self,
        df: pd.DataFrame,
        commission_bps: float,
        slippage_bps: float,
        strategy_name: str | None,
        mode: str,
    ) -> StrategyRun:
        config = BacktestConfig(commission_bps=commission_bps, slippage_bps=slippage_bps)
        if mode == "multi":
            return self._simulate_dynamic_multi_strategy(df, config)
        return self.registry.get(strategy_name or "quality_pullback_v1").simulate(df, config)

    def _simulate_dynamic_multi_strategy(self, df: pd.DataFrame, config: BacktestConfig) -> StrategyRun:
        pullback = QualityPullbackV2()
        trend = TrendCompounderV1()
        reversion = MeanReversionV1()
        trades = []
        equity_rows = []
        in_trade = False
        active_strategy: str | None = None
        active_regime = "no_trade"
        active_reasoning: list[str] = []
        equity = 1.0
        entry_equity = 1.0
        entry_price = 0.0
        entry_date = None
        entry_position = 0
        peak_price = 0.0
        regime_counts: dict[str, int] = {}
        strategy_counts: dict[str, int] = {}

        last_position = len(df) - 1
        for position, (_, row) in enumerate(df.iterrows()):
            close = float(row["close"])
            current_equity = equity
            exited_this_bar = False
            if in_trade and active_strategy:
                peak_price = max(peak_price, close)
                current_equity = entry_equity * (close / entry_price)
                gross_return = (close / entry_price) - 1
                bars_held = position - entry_position
                exit_reason = self._dynamic_exit_reason(
                    active_strategy,
                    row,
                    close,
                    gross_return,
                    peak_price,
                    bars_held,
                )
                if exit_reason:
                    equity = equity * (1 + config.net_return(gross_return))
                    current_equity = equity
                    record = trade_record(entry_date, row["date"], entry_price, close, exit_reason, gross_return, config)
                    record["strategy_name"] = active_strategy
                    record["regime"] = active_regime
                    trades.append(record)
                    in_trade = False
                    exited_this_bar = True

            if not in_trade and not exited_this_bar and position < last_position:
                selection = self.selector.select_row(row)
                if selection.strategy_name:
                    strategy = {"quality_pullback_v2": pullback, "trend_compounder_v1": trend, "mean_reversion_v1": reversion}.get(
                        selection.strategy_name
                    )
                    if strategy and strategy.entry_signal(row):
                        in_trade = True
                        active_strategy = selection.strategy_name
                        active_regime = selection.regime
                        active_reasoning = selection.reasoning
                        regime_counts[active_regime] = regime_counts.get(active_regime, 0) + 1
                        strategy_counts[active_strategy] = strategy_counts.get(active_strategy, 0) + 1
                        entry_price = close
                        entry_date = row["date"]
                        entry_position = position
                        peak_price = close
                        entry_equity = equity * (1 - config.one_way_cost)
                        current_equity = entry_equity

            equity_rows.append({"date": row["date"], "equity": current_equity})

        if in_trade and active_strategy and entry_date is not None and equity_rows:
            final_row = df.iloc[-1]
            final_close = float(final_row["close"])
            gross_return = (final_close / entry_price) - 1
            equity = equity * (1 + config.net_return(gross_return))
            equity_rows[-1]["equity"] = equity
            record = trade_record(entry_date, final_row["date"], entry_price, final_close, "end_of_data", gross_return, config)
            record["strategy_name"] = active_strategy
            record["regime"] = active_regime
            trades.append(record)

        dominant_regime = max(regime_counts, key=regime_counts.get) if regime_counts else "no_trade"
        dominant_strategy = max(strategy_counts, key=strategy_counts.get) if strategy_counts else "no_trade"
        reasoning = [
            "Point-in-time multi-strategy simulation selected strategy at each historical entry.",
            f"Dominant strategy {dominant_strategy}; dominant regime {dominant_regime}.",
        ]
        if active_reasoning:
            reasoning.extend(active_reasoning)
        return StrategyRun("dynamic_multi_strategy_v1", trades, pd.DataFrame(equity_rows), dominant_regime, reasoning)

    def _dynamic_exit_reason(
        self,
        strategy_name: str,
        row: pd.Series,
        close: float,
        gross_return: float,
        peak_price: float,
        bars_held: int,
    ) -> str | None:
        if strategy_name == "quality_pullback_v2":
            return QualityPullbackV2().exit_reason(row, close, gross_return, peak_price, bars_held)
        if strategy_name == "trend_compounder_v1":
            return TrendCompounderV1().exit_reason(row, close, peak_price)
        if strategy_name == "mean_reversion_v1":
            return MeanReversionV1().exit_reason(row, gross_return, bars_held)
        return None

    def _metrics_from_run(
        self,
        df: pd.DataFrame,
        strategy_run: StrategyRun,
        commission_bps: float,
        slippage_bps: float,
        history_period: str,
    ) -> dict:
        trades = strategy_run.trades
        daily_equity = strategy_run.daily_equity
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
        yearly = self._yearly_breakdown(daily_equity)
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
        return {
            "total_return": total_return,
            "win_rate": win_rate,
            "max_drawdown": max_drawdown,
            "average_trade_duration": avg_duration,
            "details": {
                "commission_bps": commission_bps,
                "slippage_bps": slippage_bps,
                "round_trip_cost_bps": self._round_trip_cost_bps(commission_bps, slippage_bps),
                "simulation_version": LEGACY_SIMULATION_VERSION
                if strategy_run.strategy_name == "quality_pullback_v1"
                else SIMULATION_VERSION,
                "history_period": history_period,
                "price_basis": "adjusted_close_with_close_fallback",
                "strategy_name": strategy_run.strategy_name,
                "regime": strategy_run.regime,
                "strategy_selection_reasoning": strategy_run.reasoning,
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
                "reliability": self._reliability_label(len(trades), len(df)),
                "bar_count": len(df),
                "history_years": years,
                "avg_trade_return_ci": self._bootstrap_mean_ci(returns),
                "yearly": yearly,
                "gross_returns": gross_returns[-25:],
                "trades": trades[-25:],
            },
        }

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
        return QualityPullbackV1().exit_reason(gross_return, rsi)

    def _quality_pullback_entry_signal(self, row: pd.Series) -> bool:
        return QualityPullbackV1().entry_signal(row)

    def _price_frame_for_symbol(self, symbol: str, history_period: str) -> pd.DataFrame:
        ticker = self.repo.get_ticker(symbol)
        if not ticker:
            return pd.DataFrame()
        bars = self.repo.get_daily_bars(ticker.id)
        df = pd.DataFrame([{"date": b.date, "close": self._backtest_price(b)} for b in bars]).dropna()
        return self._filter_history_window(df, history_period)

    def _simulate_equal_weight_portfolio(self, price_frames: dict[str, pd.DataFrame], rebalance: str) -> pd.DataFrame:
        prices = pd.concat(
            [frame.set_index("date")["close"].rename(symbol) for symbol, frame in price_frames.items()],
            axis=1,
        ).dropna(how="all").sort_index().ffill().dropna(how="any")
        if prices.empty:
            return pd.DataFrame(columns=["date", "equity"])
        prices.index = pd.to_datetime(prices.index)
        frequency = "W-FRI" if rebalance == "weekly" else "ME"
        rebalance_dates = set(prices.resample(frequency).last().index.date)
        weights = pd.Series(1 / len(prices.columns), index=prices.columns)
        equity = 1.0
        rows = [{"date": prices.index[0].date(), "equity": equity}]
        previous_prices = prices.iloc[0]
        for date_index, current_prices in prices.iloc[1:].iterrows():
            daily_returns = (current_prices / previous_prices) - 1
            equity *= float(1 + (daily_returns * weights).sum())
            rows.append({"date": date_index.date(), "equity": equity})
            if date_index.date() in rebalance_dates:
                weights = pd.Series(1 / len(prices.columns), index=prices.columns)
            previous_prices = current_prices
        return pd.DataFrame(rows)

    def _benchmark_result(self, symbol: str, history_period: str, equity_curve: pd.DataFrame) -> dict:
        frame = self._price_frame_for_symbol(symbol, history_period)
        if frame.empty or equity_curve.empty:
            return {"total_return": None}
        start = equity_curve["date"].iloc[0]
        end = equity_curve["date"].iloc[-1]
        work = frame[(frame["date"] >= start) & (frame["date"] <= end)]
        if len(work) < 2:
            return {"total_return": None}
        return {"total_return": float((work["close"].iloc[-1] / work["close"].iloc[0]) - 1)}

    def _json_equity_curve(self, equity_curve: pd.DataFrame) -> list[dict]:
        return [
            {"date": row["date"].isoformat(), "equity": float(row["equity"])}
            for row in equity_curve.tail(260).to_dict("records")
        ]

    def _max_drawdown(self, equity: pd.Series) -> float:
        if equity.empty:
            return 0.0
        return float(((equity / equity.cummax()) - 1).min())

    def _sharpe(self, daily_returns: pd.Series) -> float | None:
        std = daily_returns.std()
        if daily_returns.empty or std == 0 or pd.isna(std):
            return None
        value = (daily_returns.mean() / std) * (252 ** 0.5)
        return None if pd.isna(value) else float(value)

    def _sortino(self, daily_returns: pd.Series) -> float | None:
        downside = daily_returns[daily_returns < 0]
        downside_std = downside.std()
        if daily_returns.empty or downside_std == 0 or pd.isna(downside_std):
            return None
        value = (daily_returns.mean() / downside_std) * (252 ** 0.5)
        return None if pd.isna(value) else float(value)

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
