from app.models import NewsEvent
from app.services.news import service as news_service
from app.services.news.service import NewsService, classify_context
from app.services.scoring.service import ScoringService


class FakeDb:
    def __init__(self) -> None:
        self.committed = False

    def commit(self) -> None:
        self.committed = True


class FakeRepo:
    def list_tickers(self, limit=None):
        return [FakeTicker("AAPL"), FakeTicker("AIR.PA")]


class FakeTicker:
    def __init__(self, symbol: str) -> None:
        self.symbol = symbol


def test_classify_context_labels() -> None:
    assert classify_context("Company raises guidance after strong growth") == "positive"
    assert classify_context("Company faces investigation after weak quarter") == "caution"
    assert classify_context("Company warns of bankruptcy and default risk") == "high_risk"
    assert classify_context("Company announces annual meeting date") == "neutral"


def test_refresh_symbols_returns_partial_when_one_symbol_fails(monkeypatch) -> None:
    db = FakeDb()
    service = NewsService.__new__(NewsService)
    service.db = db
    service.repo = FakeRepo()

    monkeypatch.setattr(news_service.settings, "finnhub_api_key", "configured_key")

    def refresh_symbol(symbol: str) -> dict:
        if symbol == "AIR.PA":
            raise RuntimeError("Finnhub 403")
        return {"symbol": symbol, "inserted": 2}

    service.refresh_symbol = refresh_symbol

    result = service.refresh_symbols(limit=2)

    assert result["status"] == "partial"
    assert result["refreshed"] == 1
    assert result["items"] == [{"symbol": "AAPL", "inserted": 2}]
    assert result["errors"] == [{"symbol": "AIR.PA", "error": "Finnhub 403"}]
    assert db.committed is True


def test_scoring_context_uses_news_labels() -> None:
    service = ScoringService.__new__(ScoringService)

    assert service._context_score([]) == (70.0, ["No recent risk news found or Finnhub not configured"])
    assert service._context_score([NewsEvent(context_label="positive")]) == (
        85.0,
        ["Recent positive news keyword detected"],
    )
    assert service._context_score([NewsEvent(context_label="caution")]) == (
        45.0,
        ["Recent cautionary news keyword detected"],
    )
    assert service._context_score([NewsEvent(context_label="high_risk")]) == (
        20.0,
        ["Recent high-risk news keyword detected"],
    )
