from app.services.backtesting.base import BacktestStrategy
from app.services.backtesting.strategies.mean_reversion_v1 import MeanReversionV1
from app.services.backtesting.strategies.quality_pullback_v1 import QualityPullbackV1
from app.services.backtesting.strategies.quality_pullback_v2 import QualityPullbackV2
from app.services.backtesting.strategies.trend_compounder_v1 import TrendCompounderV1


class StrategyRegistry:
    def __init__(self) -> None:
        self._strategies: dict[str, BacktestStrategy] = {}
        for strategy in [
            QualityPullbackV1(),
            QualityPullbackV2(),
            TrendCompounderV1(),
            MeanReversionV1(),
        ]:
            self.register(strategy)

    def register(self, strategy: BacktestStrategy) -> None:
        self._strategies[strategy.name] = strategy

    def get(self, name: str) -> BacktestStrategy:
        if name not in self._strategies:
            available = ", ".join(sorted(self._strategies))
            raise ValueError(f"Unknown strategy '{name}'. Available strategies: {available}")
        return self._strategies[name]

    def names(self) -> list[str]:
        return sorted(self._strategies)
