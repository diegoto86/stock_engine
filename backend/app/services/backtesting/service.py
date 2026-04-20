from datetime import datetime, timezone

import pandas as pd
from sqlalchemy.orm import Session

from app.repositories import MarketRepository


class BacktestingService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = MarketRepository(db)

    def run_for_symbol(self, symbol: str) -> dict:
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
                ret = (close / entry_price) - 1
                exit_signal = ret >= 0.15 or ret <= -0.08 or row["rsi"] > 62
                if exit_signal:
                    trades.append({"entry_date": entry_date, "exit_date": row["date"], "return": ret})
                    in_trade = False

        returns = [trade["return"] for trade in trades]
        total_return = float(pd.Series([(1 + r) for r in returns]).prod() - 1) if returns else 0.0
        win_rate = float(sum(1 for r in returns if r > 0) / len(returns)) if returns else 0.0
        equity = pd.Series([(1 + r) for r in returns]).cumprod() if returns else pd.Series([1.0])
        max_drawdown = float(((equity / equity.cummax()) - 1).min())
        avg_duration = (
            float(pd.Series([(t["exit_date"] - t["entry_date"]).days for t in trades]).mean())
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
                "details": {"trades": trades[-25:]},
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
