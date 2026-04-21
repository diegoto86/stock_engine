from dataclasses import dataclass
from typing import Protocol

import pandas as pd


@dataclass(frozen=True)
class BacktestConfig:
    commission_bps: float
    slippage_bps: float

    @property
    def one_way_cost(self) -> float:
        return (self.commission_bps + self.slippage_bps) / 10_000

    @property
    def round_trip_cost_bps(self) -> float:
        return 2 * (self.commission_bps + self.slippage_bps)

    def net_return(self, gross_return: float) -> float:
        return gross_return - (self.round_trip_cost_bps / 10_000)


@dataclass
class StrategyRun:
    strategy_name: str
    trades: list[dict]
    daily_equity: pd.DataFrame
    regime: str
    reasoning: list[str]


class BacktestStrategy(Protocol):
    name: str

    def simulate(self, df: pd.DataFrame, config: BacktestConfig) -> StrategyRun:
        ...


def has_values(row: pd.Series, columns: list[str]) -> bool:
    return not any(pd.isna(row[column]) for column in columns)


def trade_record(
    entry_date: object,
    exit_date: object,
    entry_price: float,
    exit_price: float,
    exit_reason: str,
    gross_return: float,
    config: BacktestConfig,
) -> dict:
    return {
        "entry_date": entry_date.isoformat(),
        "exit_date": exit_date.isoformat(),
        "entry_price": entry_price,
        "exit_price": exit_price,
        "exit_reason": exit_reason,
        "gross_return": gross_return,
        "return": config.net_return(gross_return),
        "cost_bps": config.round_trip_cost_bps,
    }
