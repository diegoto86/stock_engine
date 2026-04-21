from dataclasses import dataclass
from statistics import mean
from typing import Callable

from app.models import FundamentalSnapshot

MIN_DISTRIBUTION_SIZE = 3
FUNDAMENTAL_V2_WEIGHTS = {
    "quality": 0.40,
    "growth": 0.30,
    "valuation": 0.20,
    "balance": 0.10,
}


@dataclass(frozen=True)
class MetricSpec:
    name: str
    component: str
    getter: Callable[[FundamentalSnapshot], float | None]
    higher_is_better: bool
    fallback_min: float
    fallback_max: float


@dataclass
class FundamentalV2Result:
    score: float
    components: dict
    flags: list[str]
    penalty: float


class FundamentalScoringV2:
    def __init__(self, weights: dict[str, float] | None = None):
        self.weights = weights or FUNDAMENTAL_V2_WEIGHTS
        self.metrics = self._metrics()

    def score(
        self,
        fundamental: FundamentalSnapshot | None,
        sector_peers: list[FundamentalSnapshot],
        global_peers: list[FundamentalSnapshot],
    ) -> FundamentalV2Result:
        if fundamental is None:
            components = self._neutral_components("missing_fundamentals")
            return FundamentalV2Result(35.0, components, ["missing_fundamentals"], 15.0)

        component_scores: dict[str, list[float]] = {component: [] for component in self.weights}
        metric_details: dict[str, dict] = {}
        for metric in self.metrics:
            value = metric.getter(fundamental)
            score, basis, sample_size = self._metric_score(metric, value, sector_peers, global_peers)
            component_scores[metric.component].append(score)
            metric_details[metric.name] = {
                "value": value,
                "score": score,
                "basis": basis,
                "sample_size": sample_size,
            }

        components = {
            component: round(mean(scores), 2) if scores else 50.0
            for component, scores in component_scores.items()
        }
        flags, penalty = self._data_quality(fundamental, metric_details)
        raw_score = sum(self.weights[component] * components[component] for component in self.weights)
        adjusted_score = max(0.0, min(100.0, raw_score - penalty))
        components["weights"] = self.weights
        components["metrics"] = metric_details
        components["raw_score"] = round(raw_score, 2)
        components["penalty"] = round(penalty, 2)
        components["flags"] = flags
        return FundamentalV2Result(round(adjusted_score, 2), components, flags, round(penalty, 2))

    def _metric_score(
        self,
        metric: MetricSpec,
        value: float | None,
        sector_peers: list[FundamentalSnapshot],
        global_peers: list[FundamentalSnapshot],
    ) -> tuple[float, str, int]:
        if value is None:
            return 50.0, "missing_neutral", 0

        sector_values = self._values(metric, sector_peers)
        if len(sector_values) >= MIN_DISTRIBUTION_SIZE:
            return self._percentile_score(value, sector_values, metric.higher_is_better), "sector_percentile", len(sector_values)

        global_values = self._values(metric, global_peers)
        if len(global_values) >= MIN_DISTRIBUTION_SIZE:
            return self._percentile_score(value, global_values, metric.higher_is_better), "global_percentile", len(global_values)

        return self._bounded_score(value, metric), "bounded_fallback", 0

    def _values(self, metric: MetricSpec, peers: list[FundamentalSnapshot]) -> list[float]:
        values = []
        for peer in peers:
            value = metric.getter(peer)
            if value is not None:
                values.append(value)
        return values

    def _percentile_score(self, value: float, values: list[float], higher_is_better: bool) -> float:
        below = sum(1 for peer_value in values if peer_value < value)
        equal = sum(1 for peer_value in values if peer_value == value)
        percentile = 100 * ((below + (0.5 * equal)) / len(values))
        score = percentile if higher_is_better else 100 - percentile
        return round(max(0, min(100, score)), 2)

    def _bounded_score(self, value: float, metric: MetricSpec) -> float:
        if metric.fallback_max == metric.fallback_min:
            return 50.0
        normalized = (value - metric.fallback_min) / (metric.fallback_max - metric.fallback_min)
        if not metric.higher_is_better:
            normalized = 1 - normalized
        return round(max(0, min(100, normalized * 100)), 2)

    def _data_quality(self, f: FundamentalSnapshot, metric_details: dict[str, dict]) -> tuple[list[str], float]:
        flags: list[str] = []
        penalty = 0.0
        missing = sum(1 for detail in metric_details.values() if detail["basis"] == "missing_neutral")
        if missing >= 8:
            flags.append("fundamental_v2_missing_many_metrics")
            penalty += 8
        elif missing >= 4:
            flags.append("fundamental_v2_missing_some_metrics")
            penalty += 4

        if (
            f.return_on_equity is not None
            and f.return_on_equity < 0
            and f.return_on_invested_capital is not None
            and f.return_on_invested_capital > 0.20
        ):
            flags.append("suspicious_negative_roe_high_roic")
            penalty += 8

        has_negative_margin = any(
            margin is not None and margin < 0
            for margin in (f.gross_margin, f.net_margin, f.operating_margin, f.free_cash_flow_margin)
        )
        high_valuation = (f.trailing_pe is not None and f.trailing_pe > 60) or (
            f.enterprise_to_ebitda is not None and f.enterprise_to_ebitda > 35
        )
        if has_negative_margin and high_valuation:
            flags.append("suspicious_negative_margins_high_valuation")
            penalty += 6

        if f.free_cash_flow is not None and f.free_cash_flow < 0 and f.free_cash_flow_margin is not None:
            flags.append("negative_free_cash_flow")
            penalty += 3

        return flags, penalty

    def _neutral_components(self, flag: str) -> dict:
        return {
            "quality": 35.0,
            "growth": 35.0,
            "valuation": 35.0,
            "balance": 35.0,
            "weights": self.weights,
            "metrics": {},
            "raw_score": 35.0,
            "penalty": 15.0,
            "flags": [flag],
        }

    def _metrics(self) -> list[MetricSpec]:
        return [
            MetricSpec("roic", "quality", lambda f: f.return_on_invested_capital, True, -0.05, 0.30),
            MetricSpec("roe", "quality", lambda f: f.return_on_equity, True, -0.10, 0.35),
            MetricSpec("gross_margin", "quality", lambda f: f.gross_margin, True, 0.10, 0.70),
            MetricSpec("net_margin", "quality", lambda f: f.net_margin, True, -0.10, 0.30),
            MetricSpec("fcf_margin", "quality", lambda f: f.free_cash_flow_margin, True, -0.10, 0.25),
            MetricSpec("revenue_cagr_3y", "growth", lambda f: f.revenue_cagr_3y or f.revenue_growth, True, -0.10, 0.25),
            MetricSpec("revenue_cagr_5y", "growth", lambda f: f.revenue_cagr_5y, True, -0.05, 0.18),
            MetricSpec("eps_cagr_3y", "growth", lambda f: f.eps_cagr_3y or f.earnings_growth, True, -0.15, 0.30),
            MetricSpec("eps_cagr_5y", "growth", lambda f: f.eps_cagr_5y, True, -0.10, 0.22),
            MetricSpec("fcf_cagr_3y", "growth", lambda f: f.fcf_cagr_3y, True, -0.15, 0.30),
            MetricSpec("fcf_cagr_5y", "growth", lambda f: f.fcf_cagr_5y, True, -0.10, 0.22),
            MetricSpec("trailing_pe", "valuation", lambda f: f.trailing_pe if f.trailing_pe and f.trailing_pe > 0 else None, False, 8.0, 60.0),
            MetricSpec("forward_pe", "valuation", lambda f: f.forward_pe if f.forward_pe and f.forward_pe > 0 else None, False, 8.0, 50.0),
            MetricSpec("ev_ebitda", "valuation", lambda f: f.enterprise_to_ebitda if f.enterprise_to_ebitda and f.enterprise_to_ebitda > 0 else None, False, 4.0, 35.0),
            MetricSpec("p_fcf", "valuation", self._price_to_fcf, False, 8.0, 60.0),
            MetricSpec("debt_ebitda", "balance", self._debt_to_ebitda, False, 0.0, 6.0),
            MetricSpec("interest_coverage", "balance", lambda f: f.interest_coverage, True, 0.0, 15.0),
            MetricSpec("current_ratio", "balance", lambda f: f.current_ratio, True, 0.6, 3.0),
            MetricSpec("net_debt_fcf", "balance", self._net_debt_to_fcf, False, -2.0, 8.0),
        ]

    def _price_to_fcf(self, f: FundamentalSnapshot) -> float | None:
        if f.market_cap is None or f.free_cash_flow in (None, 0) or f.free_cash_flow <= 0:
            return None
        return f.market_cap / f.free_cash_flow

    def _debt_to_ebitda(self, f: FundamentalSnapshot) -> float | None:
        if f.total_debt is None or f.ebitda in (None, 0) or f.ebitda <= 0:
            return None
        return f.total_debt / f.ebitda

    def _net_debt_to_fcf(self, f: FundamentalSnapshot) -> float | None:
        if f.total_debt is None or f.free_cash_flow in (None, 0) or f.free_cash_flow <= 0:
            return None
        return (f.total_debt - (f.total_cash or 0)) / f.free_cash_flow
