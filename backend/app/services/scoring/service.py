from dataclasses import dataclass
from datetime import date

from sqlalchemy.orm import Session

from app.models import FundamentalSnapshot, NewsEvent, TechnicalSnapshot, Ticker
from app.repositories import MarketRepository
from app.services.data_quality.service import DataQualityService
from app.services.scoring.fundamental_v2 import FundamentalScoringV2

CALIBRATION_MIN_PEERS = 3
CALIBRATION_BLEND = 0.30


def _score_bool(value: bool | None, positive: float = 10) -> float:
    if value is None:
        return positive / 2
    return positive if value else 0


@dataclass
class RawScore:
    ticker: Ticker
    snapshot_date: date
    fundamental_score: float
    technical_score: float
    context_score: float
    reasons: list[str]
    sector: str | None
    fundamental: FundamentalSnapshot | None = None
    fundamental_score_v2: float | None = None
    fundamental_components_v2: dict | None = None
    data_quality_flag: str | None = None
    data_quality_penalty: float = 0.0


class ScoringService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = MarketRepository(db)
        self.data_quality = DataQualityService(db)
        self.fundamental_v2 = FundamentalScoringV2()

    def score_all(self, symbols: list[str] | None = None, limit: int | None = None) -> dict:
        tickers = (
            [self.repo.upsert_ticker(symbol) for symbol in symbols]
            if symbols
            else self.repo.list_tickers(limit=limit)
        )
        raw_scores = [self._build_raw_score(ticker.symbol) for ticker in tickers]
        raw_scores = self._apply_fundamental_v2(raw_scores)
        calibrated_scores = self._calibrate_scores(raw_scores)
        items = [self._persist_score(raw_score) for raw_score in calibrated_scores]
        self.db.commit()
        return {"scored": len(items), "items": items}

    def score_symbol(self, symbol: str) -> dict:
        raw_score = self._build_raw_score(symbol)
        raw_score = self._apply_fundamental_v2([raw_score], self._latest_fundamental_universe())[0]
        item = self._persist_score(raw_score)
        self.db.commit()
        return item

    def _build_raw_score(self, symbol: str) -> RawScore:
        ticker = self.repo.get_ticker(symbol) or self.repo.upsert_ticker(symbol)
        fundamental = self.repo.latest_fundamental(ticker.id)
        technical = self.repo.latest_technical(ticker.id)
        news = self.repo.recent_news(ticker.id, limit=10)

        fundamental_score, fundamental_reasons = self._fundamental_score(fundamental)
        technical_score, technical_reasons = self._technical_score(technical)
        context_score, context_reasons = self._context_score(news)

        fundamental_score, technical_score, quality_reasons, data_quality_flag, data_quality_penalty = self._apply_data_quality_adjustment(
            symbol,
            fundamental_score,
            technical_score,
        )
        reasons = quality_reasons + fundamental_reasons + technical_reasons + context_reasons
        snapshot_date = technical.snapshot_date if technical else date.today()
        return RawScore(
            ticker=ticker,
            snapshot_date=snapshot_date,
            fundamental_score=fundamental_score,
            technical_score=technical_score,
            context_score=context_score,
            reasons=reasons,
            sector=fundamental.sector if fundamental else None,
            fundamental=fundamental,
            data_quality_flag=data_quality_flag,
            data_quality_penalty=data_quality_penalty,
        )

    def _apply_data_quality_adjustment(
        self,
        symbol: str,
        fundamental_score: float,
        technical_score: float,
    ) -> tuple[float, float, list[str], str | None, float]:
        quality = self.data_quality.evaluate_symbol(symbol)
        completeness_score = quality["completeness_score"]
        flags = quality["consistency_flags"]
        penalty = 0.0
        if completeness_score < 50:
            penalty += 10
        elif completeness_score < 70:
            penalty += 5
        if any(flag.startswith("critical_") for flag in flags):
            penalty += 10
        elif flags:
            penalty += 3
        if penalty == 0:
            return fundamental_score, technical_score, [], None, 0.0
        adjusted_fundamental = round(max(0, fundamental_score - penalty), 2)
        adjusted_technical = round(max(0, technical_score - (penalty / 2)), 2)
        flag = "critical" if any(flag.startswith("critical_") for flag in flags) else "warning"
        return adjusted_fundamental, adjusted_technical, [
            (
                f"Data quality adjustment: completeness {completeness_score:.1f}, "
                f"flags {', '.join(flags) if flags else 'none'}, penalty {penalty:.1f}"
            )
        ], flag, penalty

    def _apply_fundamental_v2(
        self,
        raw_scores: list[RawScore],
        extra_fundamentals: list[FundamentalSnapshot] | None = None,
    ) -> list[RawScore]:
        fundamentals = [raw_score.fundamental for raw_score in raw_scores if raw_score.fundamental is not None]
        if extra_fundamentals:
            known_ids = {fundamental.id for fundamental in fundamentals}
            fundamentals.extend(fundamental for fundamental in extra_fundamentals if fundamental.id not in known_ids)
        by_sector: dict[str, list[FundamentalSnapshot]] = {}
        for fundamental in fundamentals:
            if fundamental.sector:
                by_sector.setdefault(fundamental.sector, []).append(fundamental)

        scored: list[RawScore] = []
        for raw_score in raw_scores:
            result = self.fundamental_v2.score(
                raw_score.fundamental,
                by_sector.get(raw_score.sector or "", []),
                fundamentals,
            )
            reasons = [
                (
                    "Fundamental V2: "
                    f"quality {result.components['quality']:.1f}, "
                    f"growth {result.components['growth']:.1f}, "
                    f"valuation {result.components['valuation']:.1f}, "
                    f"balance {result.components['balance']:.1f}"
                )
            ] + raw_score.reasons
            if result.flags:
                reasons.insert(
                    0,
                    f"Fundamental V2 data quality: flags {', '.join(result.flags)}, penalty {result.penalty:.1f}",
                )
            combined_penalty = raw_score.data_quality_penalty + result.penalty
            data_quality_flag = raw_score.data_quality_flag
            if result.flags:
                data_quality_flag = data_quality_flag or "warning"
            scored.append(
                RawScore(
                    ticker=raw_score.ticker,
                    snapshot_date=raw_score.snapshot_date,
                    fundamental_score=result.score,
                    technical_score=raw_score.technical_score,
                    context_score=raw_score.context_score,
                    reasons=reasons,
                    sector=raw_score.sector,
                    fundamental=raw_score.fundamental,
                    fundamental_score_v2=result.score,
                    fundamental_components_v2=result.components,
                    data_quality_flag=data_quality_flag,
                    data_quality_penalty=round(combined_penalty, 2),
                )
            )
        return scored

    def _latest_fundamental_universe(self) -> list[FundamentalSnapshot]:
        try:
            return [fundamental for _, fundamental in self.repo.list_latest_fundamentals()]
        except Exception:
            return []

    def _persist_score(self, raw_score: RawScore) -> dict:
        composite = round(
            (0.40 * raw_score.fundamental_score)
            + (0.45 * raw_score.technical_score)
            + (0.15 * raw_score.context_score),
            2,
        )
        action = self._action_label(
            composite,
            raw_score.fundamental_score,
            raw_score.technical_score,
            raw_score.context_score,
        )
        self.repo.upsert_score(
            raw_score.ticker.id,
            raw_score.snapshot_date,
            {
                "fundamental_score": raw_score.fundamental_score,
                "technical_score": raw_score.technical_score,
                "context_score": raw_score.context_score,
                "composite_score": composite,
                "fundamental_score_v2": raw_score.fundamental_score_v2,
                "fundamental_components_v2": raw_score.fundamental_components_v2,
                "data_quality_flag": raw_score.data_quality_flag,
                "data_quality_penalty": raw_score.data_quality_penalty,
                "action_label": action,
                "reasons": raw_score.reasons[:12],
            },
        )
        return {
            "symbol": raw_score.ticker.symbol,
            "composite_score": composite,
            "fundamental_score": raw_score.fundamental_score,
            "fundamental_score_v2": raw_score.fundamental_score_v2,
            "action_label": action,
            "reasons": raw_score.reasons[:5],
        }

    def _calibrate_scores(self, raw_scores: list[RawScore]) -> list[RawScore]:
        by_sector: dict[str, list[RawScore]] = {}
        for raw_score in raw_scores:
            if raw_score.sector:
                by_sector.setdefault(raw_score.sector, []).append(raw_score)

        calibrated = []
        for raw_score in raw_scores:
            peers = by_sector.get(raw_score.sector or "", [])
            if len(peers) < CALIBRATION_MIN_PEERS:
                calibrated.append(raw_score)
                continue

            fundamental = raw_score.fundamental_score
            if raw_score.fundamental_components_v2 is None:
                fundamental = self._blend_with_percentile(
                    raw_score.fundamental_score,
                    [peer.fundamental_score for peer in peers],
                )
            technical = self._blend_with_percentile(
                raw_score.technical_score,
                [peer.technical_score for peer in peers],
            )
            reasons = raw_score.reasons + [
                (
                    f"Sector calibration {raw_score.sector}: "
                    f"fundamental {raw_score.fundamental_score:.1f}->{fundamental:.1f}, "
                    f"technical {raw_score.technical_score:.1f}->{technical:.1f} "
                    f"using {len(peers)} peers"
                )
            ]
            calibrated.append(
                RawScore(
                    ticker=raw_score.ticker,
                    snapshot_date=raw_score.snapshot_date,
                    fundamental_score=fundamental,
                    technical_score=technical,
                    context_score=raw_score.context_score,
                    reasons=reasons,
                    sector=raw_score.sector,
                    fundamental=raw_score.fundamental,
                    fundamental_score_v2=raw_score.fundamental_score_v2,
                    fundamental_components_v2=raw_score.fundamental_components_v2,
                    data_quality_flag=raw_score.data_quality_flag,
                    data_quality_penalty=raw_score.data_quality_penalty,
                )
            )
        return calibrated

    def _blend_with_percentile(self, value: float, peer_values: list[float]) -> float:
        percentile_score = self._percentile_score(value, peer_values)
        calibrated = (value * (1 - CALIBRATION_BLEND)) + (percentile_score * CALIBRATION_BLEND)
        return round(max(0, min(100, calibrated)), 2)

    def _percentile_score(self, value: float, peer_values: list[float]) -> float:
        below = sum(1 for peer_value in peer_values if peer_value < value)
        equal = sum(1 for peer_value in peer_values if peer_value == value)
        return round(100 * ((below + (0.5 * equal)) / len(peer_values)), 2)

    def _fundamental_score(self, f: FundamentalSnapshot | None) -> tuple[float, list[str]]:
        if not f:
            return 50.0, ["No fundamental snapshot yet; neutral fundamental score"]
        score = 40.0
        reasons: list[str] = []
        if f.revenue_growth is not None:
            score += 12 if f.revenue_growth > 0.08 else 4 if f.revenue_growth > 0 else -8
            reasons.append(f"Revenue growth {f.revenue_growth:.1%}")
        if f.earnings_growth is not None:
            score += 12 if f.earnings_growth > 0.08 else 4 if f.earnings_growth > 0 else -8
            reasons.append(f"Earnings growth {f.earnings_growth:.1%}")
        if f.operating_margin is not None:
            score += 12 if f.operating_margin > 0.15 else 5 if f.operating_margin > 0.05 else -5
            reasons.append(f"Operating margin {f.operating_margin:.1%}")
        if f.trailing_pe is not None:
            score += 8 if 0 < f.trailing_pe < 30 else -6 if f.trailing_pe > 60 else 0
            reasons.append(f"Trailing PE {f.trailing_pe:.1f}")
        if f.return_on_equity is not None:
            score += 8 if f.return_on_equity > 0.12 else 2 if f.return_on_equity > 0 else -4
            reasons.append(f"ROE {f.return_on_equity:.1%}")
        score += _score_bool(f.free_cash_flow_positive, 8)
        if f.free_cash_flow_positive is not None:
            reasons.append("Positive free cash flow" if f.free_cash_flow_positive else "Free cash flow not positive")
        return round(max(0, min(100, score)), 2), reasons or ["Limited fundamental data; neutral-biased score"]

    def _technical_score(self, t: TechnicalSnapshot | None) -> tuple[float, list[str]]:
        if not t:
            return 50.0, ["No technical snapshot yet; neutral technical score"]
        score = 45.0
        reasons: list[str] = []
        if t.price_above_sma200 is not None:
            score += 18 if t.price_above_sma200 else -12
            reasons.append("Price above SMA200" if t.price_above_sma200 else "Price below SMA200")
        if t.rsi_14_daily is not None:
            if 35 <= t.rsi_14_daily <= 55:
                score += 14
                reasons.append(f"Constructive daily RSI {t.rsi_14_daily:.1f}")
            elif t.rsi_14_daily < 30:
                score += 8
                reasons.append(f"Oversold daily RSI {t.rsi_14_daily:.1f}")
            elif t.rsi_14_daily > 75:
                score -= 8
                reasons.append(f"Extended daily RSI {t.rsi_14_daily:.1f}")
        if t.distance_to_sma50 is not None:
            score += 10 if -0.08 <= t.distance_to_sma50 <= 0.05 else -4
            reasons.append(f"Distance to SMA50 {t.distance_to_sma50:.1%}")
        if t.drawdown_3m is not None:
            score += 8 if -0.20 <= t.drawdown_3m <= -0.04 else -6 if t.drawdown_3m < -0.35 else 0
            reasons.append(f"Drawdown from 3m high {t.drawdown_3m:.1%}")
        if t.momentum_1m is not None:
            if 0.00 <= t.momentum_1m <= 0.12:
                score += 5
                reasons.append(f"Positive 1m momentum {t.momentum_1m:.1%}")
            elif t.momentum_1m < -0.10:
                score -= 5
                reasons.append(f"Weak 1m momentum {t.momentum_1m:.1%}")
        if t.momentum_3m is not None:
            if 0.03 <= t.momentum_3m <= 0.25:
                score += 8
                reasons.append(f"Constructive 3m momentum {t.momentum_3m:.1%}")
            elif t.momentum_3m < -0.15:
                score -= 8
                reasons.append(f"Weak 3m momentum {t.momentum_3m:.1%}")
        if t.momentum_6m is not None:
            if t.momentum_6m > 0.05:
                score += 5
                reasons.append(f"Positive 6m trend {t.momentum_6m:.1%}")
            elif t.momentum_6m < -0.20:
                score -= 6
                reasons.append(f"Negative 6m trend {t.momentum_6m:.1%}")
        if t.volatility_20d is not None:
            if 0.10 <= t.volatility_20d <= 0.45:
                score += 4
                reasons.append(f"Manageable 20d volatility {t.volatility_20d:.1%}")
            elif t.volatility_20d > 0.70:
                score -= 8
                reasons.append(f"High 20d volatility {t.volatility_20d:.1%}")
        if t.relative_volume is not None and t.relative_volume > 1.5:
            score += 5
            reasons.append(f"Elevated relative volume {t.relative_volume:.1f}x")
        return round(max(0, min(100, score)), 2), reasons

    def _context_score(self, news: list[NewsEvent]) -> tuple[float, list[str]]:
        if not news:
            return 70.0, ["No recent risk news found or Finnhub not configured"]
        labels = [item.context_label for item in news]
        if "high_risk" in labels:
            return 20.0, ["Recent high-risk news keyword detected"]
        if "caution" in labels:
            return 45.0, ["Recent cautionary news keyword detected"]
        if "positive" in labels:
            return 85.0, ["Recent positive news keyword detected"]
        return 70.0, ["Recent news context is neutral"]

    def _action_label(self, composite: float, fundamental: float, technical: float, context: float) -> str:
        if context < 35:
            return "risky_drop"
        if composite >= 75 and fundamental >= 65 and technical >= 65:
            return "buy_now"
        if composite >= 65:
            return "watch_closely"
        if fundamental >= 70 and technical < 55:
            return "quality_but_wait"
        if composite < 45:
            return "reject"
        return "watch_closely"
