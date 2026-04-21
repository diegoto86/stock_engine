from datetime import date

from sqlalchemy.orm import Session

from app.repositories import MarketRepository

FUNDAMENTAL_FIELDS = (
    "market_cap",
    "sector",
    "industry",
    "revenue_growth",
    "earnings_growth",
    "gross_margin",
    "net_margin",
    "operating_margin",
    "trailing_pe",
    "enterprise_to_ebitda",
    "free_cash_flow_margin",
    "free_cash_flow_positive",
    "return_on_equity",
)


class DataQualityService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = MarketRepository(db)

    def evaluate_symbol(self, symbol: str, as_of: date | None = None) -> dict:
        as_of = as_of or date.today()
        ticker = self.repo.get_ticker(symbol)
        if not ticker:
            return {
                "symbol": symbol.upper(),
                "completeness_score": 0.0,
                "staleness_days": {},
                "consistency_flags": ["ticker_not_found"],
                "is_acceptable": False,
            }

        daily_bars = self.repo.get_daily_bars(ticker.id, limit=260)
        fundamental = self.repo.latest_fundamental(ticker.id)
        technical = self.repo.latest_technical(ticker.id)
        news = self.repo.recent_news(ticker.id, limit=1)

        completeness_score = self._completeness_score(daily_bars, fundamental, technical)
        staleness_days = self._staleness_days(as_of, daily_bars, fundamental, technical, news)
        consistency_flags = self._consistency_flags(daily_bars, fundamental, technical, staleness_days)
        is_acceptable = completeness_score >= 70 and not any(
            flag.startswith("critical_") for flag in consistency_flags
        )

        return {
            "symbol": ticker.symbol,
            "completeness_score": completeness_score,
            "staleness_days": staleness_days,
            "consistency_flags": consistency_flags,
            "is_acceptable": is_acceptable,
        }

    def _completeness_score(self, daily_bars: list, fundamental: object | None, technical: object | None) -> float:
        checks = [
            bool(daily_bars),
            len(daily_bars) >= 50,
            len(daily_bars) >= 200,
            fundamental is not None,
            technical is not None,
        ]
        if fundamental:
            checks.extend(getattr(fundamental, field) is not None for field in FUNDAMENTAL_FIELDS)
        else:
            checks.extend(False for _ in FUNDAMENTAL_FIELDS)
        if technical:
            checks.extend(
                [
                    technical.close is not None,
                    technical.rsi_14_daily is not None,
                    technical.sma_50 is not None,
                    technical.sma_200 is not None,
                    technical.avg_20d_volume is not None,
                ]
            )
        else:
            checks.extend(False for _ in range(5))
        return round(100 * (sum(1 for check in checks if check) / len(checks)), 2)

    def _staleness_days(
        self,
        as_of: date,
        daily_bars: list,
        fundamental: object | None,
        technical: object | None,
        news: list,
    ) -> dict[str, int | None]:
        latest_price_date = max((bar.date for bar in daily_bars), default=None)
        latest_news_at = max((item.published_at for item in news if item.published_at), default=None)
        return {
            "prices": self._days_between(as_of, latest_price_date),
            "fundamentals": self._days_between(as_of, fundamental.snapshot_date if fundamental else None),
            "technicals": self._days_between(as_of, technical.snapshot_date if technical else None),
            "news": self._days_between(as_of, latest_news_at.date() if latest_news_at else None),
        }

    def _consistency_flags(
        self,
        daily_bars: list,
        fundamental: object | None,
        technical: object | None,
        staleness_days: dict[str, int | None],
    ) -> list[str]:
        flags: list[str] = []
        if not daily_bars:
            flags.append("critical_missing_prices")
        if staleness_days.get("prices") is None or staleness_days["prices"] > 7:
            flags.append("critical_stale_prices")
        if staleness_days.get("fundamentals") is None or staleness_days["fundamentals"] > 120:
            flags.append("stale_fundamentals")
        if staleness_days.get("technicals") is None or staleness_days["technicals"] > 7:
            flags.append("stale_technicals")
        if fundamental:
            if fundamental.return_on_equity is not None and abs(fundamental.return_on_equity) > 2:
                flags.append("fundamental_outlier_return_on_equity")
            if (
                getattr(fundamental, "return_on_equity", None) is not None
                and getattr(fundamental, "return_on_equity", None) < 0
                and getattr(fundamental, "return_on_invested_capital", None) is not None
                and getattr(fundamental, "return_on_invested_capital", None) > 0.20
            ):
                flags.append("fundamental_suspicious_negative_roe_high_roic")
            if fundamental.trailing_pe is not None and (fundamental.trailing_pe <= 0 or fundamental.trailing_pe > 150):
                flags.append("fundamental_outlier_trailing_pe")
            has_negative_margin = any(
                margin is not None and margin < 0
                for margin in (
                    getattr(fundamental, "gross_margin", None),
                    getattr(fundamental, "net_margin", None),
                    getattr(fundamental, "operating_margin", None),
                    getattr(fundamental, "free_cash_flow_margin", None),
                )
            )
            high_valuation = (
                getattr(fundamental, "trailing_pe", None) is not None
                and getattr(fundamental, "trailing_pe", None) > 60
            ) or (
                getattr(fundamental, "enterprise_to_ebitda", None) is not None
                and getattr(fundamental, "enterprise_to_ebitda", None) > 35
            )
            if has_negative_margin and high_valuation:
                flags.append("fundamental_suspicious_negative_margins_high_valuation")
            if fundamental.debt_to_equity is not None and fundamental.debt_to_equity < 0:
                flags.append("fundamental_invalid_debt_to_equity")
        if technical:
            if technical.rsi_14_daily is not None and not 0 <= technical.rsi_14_daily <= 100:
                flags.append("technical_invalid_rsi")
            if technical.close is not None and technical.close <= 0:
                flags.append("critical_invalid_close")
        for bar in daily_bars[-30:]:
            if any(value is not None and value < 0 for value in [bar.open, bar.high, bar.low, bar.close]):
                flags.append("critical_negative_ohlc")
                break
            if bar.high is not None and bar.low is not None and bar.high < bar.low:
                flags.append("critical_invalid_ohlc_range")
                break
        return flags

    def _days_between(self, as_of: date, value: date | None) -> int | None:
        if value is None:
            return None
        return max(0, (as_of - value).days)
