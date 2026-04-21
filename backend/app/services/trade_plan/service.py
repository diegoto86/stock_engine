from app.models import PriceBarDaily, ScoreSnapshot, TechnicalSnapshot


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


class TradePlanService:
    def build_plan(
        self,
        score: ScoreSnapshot,
        technical: TechnicalSnapshot | None,
        daily_bars: list[PriceBarDaily] | None = None,
    ) -> dict | None:
        if not technical or not technical.close or score.action_label in {"reject", "risky_drop"}:
            return None

        close = technical.close
        bars = daily_bars or []
        resistance_3m = self._recent_high(bars, 63)
        resistance_6m = self._recent_high(bars, 126)
        support_1m = self._recent_low(bars, 21)
        support_3m = self._recent_low(bars, 63)
        annual_volatility = technical.volatility_20d or 0.32
        daily_volatility = annual_volatility / (252 ** 0.5)
        entry_buffer = _clamp(daily_volatility * 1.5, 0.015, 0.06)
        has_breakout = bool(resistance_3m and close >= resistance_3m * 0.985)

        if score.action_label == "quality_but_wait" and technical.sma_50:
            anchor = self._nearest_support(close, [technical.sma_50, support_3m])
            entry_low = anchor * (1 - entry_buffer)
            entry_high = anchor * (1 + min(entry_buffer, 0.025))
            basis = "Wait for pullback near SMA50 before entry."
        elif technical.sma_20 and technical.price_above_sma200:
            anchor = self._nearest_support(close, [technical.sma_20, technical.sma_50, support_1m])
            entry_low = anchor * (1 - entry_buffer)
            entry_high = min(close * 1.015, anchor * (1 + min(entry_buffer, 0.025)))
            basis = "Entry range uses nearby support, moving averages, and 20d volatility."
        elif technical.sma_50:
            anchor = self._nearest_support(close, [technical.sma_50, support_3m])
            entry_low = anchor * (1 - entry_buffer)
            entry_high = min(close, anchor * (1 + min(entry_buffer, 0.025)))
            basis = "Entry range waits for confirmation around SMA50."
        else:
            entry_low = close * (1 - entry_buffer)
            entry_high = close * 1.01
            basis = "Entry range uses current price and 20d volatility."

        quality_bonus = _clamp((score.fundamental_score - 65) / 100, 0, 0.08)
        technical_bonus = _clamp((score.technical_score - 65) / 100, 0, 0.08)
        context_penalty = 0.04 if score.context_score < 50 else 0.0
        momentum_bonus = 0.0
        if technical.momentum_3m:
            momentum_bonus += _clamp(technical.momentum_3m / 3, -0.03, 0.07)
        if technical.momentum_6m:
            momentum_bonus += _clamp(technical.momentum_6m / 6, -0.02, 0.04)

        target_mid = 0.08 + quality_bonus + technical_bonus + momentum_bonus - context_penalty
        target_low_pct = _clamp(target_mid - 0.03, 0.05, 0.18)
        target_high_pct = _clamp(target_mid + 0.04, 0.08, 0.28)
        theoretical_low = max(entry_high * 1.04, close * (1 + target_low_pct))
        theoretical_high = max(theoretical_low * 1.02, close * (1 + target_high_pct))
        resistance = resistance_3m or resistance_6m
        if resistance and not has_breakout:
            exit_low = max(entry_high * 1.035, resistance * 0.965)
            exit_high = min(max(exit_low * 1.015, resistance * 1.015), theoretical_high)
            exit_high = max(exit_high, exit_low * 1.015)
            target_basis = "Exit range is capped near recent resistance; stretch targets require breakout."
        else:
            exit_low = theoretical_low
            exit_high = theoretical_high
            target_basis = "Exit range uses score-derived upside because price is near/above resistance."

        return {
            "entry_low": round(entry_low, 2),
            "entry_high": round(entry_high, 2),
            "exit_low": round(exit_low, 2),
            "exit_high": round(exit_high, 2),
            "basis": f"{basis} {target_basis}",
        }

    def _nearest_support(self, close: float, levels: list[float | None]) -> float:
        valid_levels = [level for level in levels if level and 0 < level <= close * 1.02]
        if not valid_levels:
            return close
        return max(valid_levels)

    def _recent_high(self, bars: list[PriceBarDaily], window: int) -> float | None:
        values = [bar.high or bar.close for bar in bars[-window:] if bar.high or bar.close]
        return max(values) if values else None

    def _recent_low(self, bars: list[PriceBarDaily], window: int) -> float | None:
        values = [bar.low or bar.close for bar in bars[-window:] if bar.low or bar.close]
        return min(values) if values else None
