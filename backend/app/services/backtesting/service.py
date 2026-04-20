from datetime import datetime, timezone

import pandas as pd
from sqlalchemy.orm import Session

from app.repositories import MarketRepository

DEFAULT_COMMISSION_BPS = 5.0
DEFAULT_SLIPPAGE_BPS = 10.0


class BacktestingService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = MarketRepository(db)

    def run_for_symbol(
        self,
        symbol: str,
        commission_bps: float = DEFAULT_COMMISSION_BPS,
        slippage_bps: float = DEFAULT_SLIPPAGE_BPS,
    ) -> dict:
        ticker = self.repo.get_ticker(symbol) or self.repo.upsert_ticker(symbol)
        bars = self.repo.get_daily_bars(ticker.id)
        if len(bars) < 220:
            return {"symbol": symbol, "status": "insufficient_data"}

        df = pd.DataFrame([{"date": b.date, "close": b.close} for b in bars]).dropna()
        df["sma50"] = df["close"].rolling(50).mean()
        df["sma200"] = df["close"].rolling(200).mean()
        df["rsi"] = self._rsi(df["close"])

        trades = []
        in_trade = False
        entry_price = 0.0
        entry_date = None
        for _, row in df.iterrows():
            close = float(row["close"])
            if not in_trade and row["close"] > row["sma200"] and row["rsi"] < 40 and row["close"] <= row["sma50"] * 1.03:
                in_trade = True
                entry_price = close
                entry_date = row["date"]
                continue
            if in_trade:
                gross_return = (close / entry_price) - 1
                net_return = self._net_return(gross_return, commission_bps, slippage_bps)
                exit_signal = gross_return >= 0.15 or gross_return <= -0.08 or row["rsi"] > 62
                if exit_signal:
                    trades.append(
                        {
                            "entry_date": entry_date.isoformat(),
                            "exit_date": row["date"].isoformat(),
                            "gross_return": gross_return,
                            "return": net_return,
                            "cost_bps": self._round_trip_cost_bps(commission_bps, slippage_bps),
                        }
                    )
                    in_trade = False

        returns = [trade["return"] for trade in trades]
        total_return = float(pd.Series([(1 + r) for r in returns]).prod() - 1) if returns else 0.0
        win_rate = float(sum(1 for r in returns if r > 0) / len(returns)) if returns else 0.0
        equity = pd.Series([(1 + r) for r in returns]).cumprod() if returns else pd.Series([1.0])
        max_drawdown = float(((equity / equity.cummax()) - 1).min())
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
                    "trades": trades[-25:],
                },
            },
        )
        self.db.commit()
        return {
            "run_id": run.id,
            "symbol": symbol,
            "total_return": result.total_return,
            "win_rate": result.win_rate,
            "max_drawdown": result.max_drawdown,
            "trade_count": result.trade_count,
            "average_trade_duration": result.average_trade_duration,
            "commission_bps": commission_bps,
            "slippage_bps": slippage_bps,
        }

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
