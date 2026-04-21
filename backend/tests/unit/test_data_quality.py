from datetime import date
from types import SimpleNamespace

from app.services.data_quality.service import DataQualityService
from app.services.scoring.service import ScoringService


def _bar(day: date, open_price: float = 10.0, high: float = 12.0, low: float = 9.0, close: float = 11.0):
    return SimpleNamespace(date=day, open=open_price, high=high, low=low, close=close)


def test_data_quality_flags_missing_ticker() -> None:
    service = DataQualityService.__new__(DataQualityService)
    service.repo = SimpleNamespace(get_ticker=lambda symbol: None)

    result = service.evaluate_symbol("missing", as_of=date(2026, 4, 20))

    assert result["symbol"] == "MISSING"
    assert result["completeness_score"] == 0.0
    assert result["consistency_flags"] == ["ticker_not_found"]
    assert result["is_acceptable"] is False


def test_consistency_flags_detect_fundamental_and_ohlcv_outliers() -> None:
    service = DataQualityService.__new__(DataQualityService)
    fundamental = SimpleNamespace(return_on_equity=62.25, trailing_pe=200.0, debt_to_equity=10.0)
    technical = SimpleNamespace(rsi_14_daily=150.0, close=11.0)
    stale = {"prices": 1, "fundamentals": 0, "technicals": 0, "news": None}

    flags = service._consistency_flags(
        [_bar(date(2026, 4, 20), high=8.0, low=9.0)],
        fundamental,
        technical,
        stale,
    )

    assert "fundamental_outlier_return_on_equity" in flags
    assert "fundamental_outlier_trailing_pe" in flags
    assert "technical_invalid_rsi" in flags
    assert "critical_invalid_ohlc_range" in flags


def test_scoring_applies_data_quality_penalty() -> None:
    service = ScoringService.__new__(ScoringService)
    service.data_quality = SimpleNamespace(
        evaluate_symbol=lambda symbol: {
            "completeness_score": 45.0,
            "consistency_flags": ["critical_stale_prices"],
        }
    )

    fundamental, technical, reasons, flag, penalty = service._apply_data_quality_adjustment("AAPL", 80.0, 70.0)

    assert fundamental == 60.0
    assert technical == 60.0
    assert flag == "critical"
    assert penalty == 20.0
    assert "Data quality adjustment" in reasons[0]
