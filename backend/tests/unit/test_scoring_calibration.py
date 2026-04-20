from datetime import date
from types import SimpleNamespace

from app.services.scoring.service import RawScore, ScoringService


def _raw(symbol: str, fundamental: float, technical: float, sector: str | None = "Technology") -> RawScore:
    return RawScore(
        ticker=SimpleNamespace(id=1, symbol=symbol),
        snapshot_date=date(2026, 4, 20),
        fundamental_score=fundamental,
        technical_score=technical,
        context_score=70.0,
        reasons=["base reason"],
        sector=sector,
    )


def test_percentile_score_uses_midrank_for_ties() -> None:
    service = ScoringService.__new__(ScoringService)

    assert service._percentile_score(50.0, [40.0, 50.0, 50.0, 80.0]) == 50.0


def test_calibrate_scores_blends_sector_percentiles_when_enough_peers() -> None:
    service = ScoringService.__new__(ScoringService)
    raw_scores = [
        _raw("LOW", 40.0, 40.0),
        _raw("MID", 60.0, 60.0),
        _raw("HIGH", 80.0, 80.0),
    ]

    calibrated = service._calibrate_scores(raw_scores)

    assert calibrated[0].fundamental_score == 33.0
    assert calibrated[1].fundamental_score == 57.0
    assert calibrated[2].fundamental_score == 81.0
    assert "Sector calibration Technology" in calibrated[1].reasons[-1]


def test_calibrate_scores_keeps_raw_score_when_sector_has_too_few_peers() -> None:
    service = ScoringService.__new__(ScoringService)
    raw_scores = [_raw("ONE", 60.0, 55.0), _raw("TWO", 70.0, 65.0)]

    calibrated = service._calibrate_scores(raw_scores)

    assert calibrated == raw_scores
