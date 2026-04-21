from types import SimpleNamespace

from app.services.scoring.fundamental_v2 import FundamentalScoringV2


def _fundamental(**overrides):
    values = {
        "id": overrides.pop("id", 1),
        "sector": overrides.pop("sector", "Technology"),
        "market_cap": 1_000.0,
        "return_on_invested_capital": 0.18,
        "return_on_equity": 0.25,
        "gross_margin": 0.60,
        "net_margin": 0.20,
        "operating_margin": 0.25,
        "free_cash_flow_margin": 0.18,
        "revenue_cagr_3y": 0.12,
        "revenue_cagr_5y": 0.10,
        "revenue_growth": None,
        "eps_cagr_3y": 0.14,
        "eps_cagr_5y": 0.12,
        "earnings_growth": None,
        "fcf_cagr_3y": 0.12,
        "fcf_cagr_5y": 0.10,
        "trailing_pe": 22.0,
        "forward_pe": 20.0,
        "enterprise_to_ebitda": 14.0,
        "total_debt": 300.0,
        "total_cash": 100.0,
        "ebitda": 200.0,
        "free_cash_flow": 100.0,
        "current_ratio": 1.8,
        "interest_coverage": 12.0,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_fundamental_v2_scores_quality_growth_valuation_and_balance() -> None:
    service = FundamentalScoringV2()
    peers = [
        _fundamental(id=1, return_on_invested_capital=0.08, revenue_cagr_3y=0.04, trailing_pe=35.0, total_debt=600.0),
        _fundamental(id=2),
        _fundamental(id=3, return_on_invested_capital=0.28, revenue_cagr_3y=0.22, trailing_pe=12.0, total_debt=100.0),
    ]

    result = service.score(peers[1], peers, peers)

    assert 0 <= result.score <= 100
    assert set(["quality", "growth", "valuation", "balance"]).issubset(result.components)
    assert result.components["metrics"]["roic"]["basis"] == "sector_percentile"
    assert result.components["metrics"]["trailing_pe"]["score"] == 50.0


def test_fundamental_v2_falls_back_to_global_distribution_when_sector_is_small() -> None:
    service = FundamentalScoringV2()
    target = _fundamental(id=1, sector="Utilities", return_on_equity=0.20)
    global_peers = [
        target,
        _fundamental(id=2, sector="Technology", return_on_equity=0.05),
        _fundamental(id=3, sector="Healthcare", return_on_equity=0.30),
    ]

    result = service.score(target, [target], global_peers)

    assert result.components["metrics"]["roe"]["basis"] == "global_percentile"


def test_fundamental_v2_uses_bounded_fallback_when_no_distribution_exists() -> None:
    service = FundamentalScoringV2()
    target = _fundamental(id=1, return_on_invested_capital=0.30)

    result = service.score(target, [target], [target])

    assert result.components["metrics"]["roic"]["basis"] == "bounded_fallback"
    assert result.components["metrics"]["roic"]["score"] == 100.0


def test_fundamental_v2_flags_anomalies_and_penalizes_score() -> None:
    service = FundamentalScoringV2()
    target = _fundamental(
        return_on_equity=-0.15,
        return_on_invested_capital=0.30,
        net_margin=-0.10,
        trailing_pe=80.0,
    )

    result = service.score(target, [target], [target])

    assert "suspicious_negative_roe_high_roic" in result.flags
    assert "suspicious_negative_margins_high_valuation" in result.flags
    assert result.penalty == 14.0


def test_same_metrics_score_differently_across_sector_distributions() -> None:
    service = FundamentalScoringV2()
    target = _fundamental(id=1, sector="Staples", return_on_equity=0.18)
    staples = [
        target,
        _fundamental(id=2, sector="Staples", return_on_equity=0.08),
        _fundamental(id=3, sector="Staples", return_on_equity=0.12),
    ]
    software = [
        _fundamental(id=4, sector="Software", return_on_equity=0.30),
        _fundamental(id=5, sector="Software", return_on_equity=0.35),
        _fundamental(id=6, sector="Software", return_on_equity=0.40),
    ]

    staples_result = service.score(target, staples, staples + software)
    software_like_result = service.score(target, software, staples + software)

    assert staples_result.components["metrics"]["roe"]["score"] > software_like_result.components["metrics"]["roe"]["score"]
