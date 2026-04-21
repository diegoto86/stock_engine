from types import SimpleNamespace

from app.services.universe import service as universe_service


def test_seed_lists_are_expanded_and_unique() -> None:
    symbols = (
        universe_service.NASDAQ_100
        + universe_service.SP500_SAMPLE
        + universe_service.EUROPE_LARGE_CAPS
    )

    assert len(set(symbols)) >= 225
    assert len(universe_service.NASDAQ_100) >= 95
    assert len(universe_service.SP500_SAMPLE) >= 80
    assert len(universe_service.EUROPE_LARGE_CAPS) >= 45


def test_table_records_extracts_matching_index_table(monkeypatch) -> None:
    tables = [
        [["Ignored", "Value"], ["A", "B"]],
        [["Symbol", "Security"], ["BRK.B", "Berkshire Hathaway"]],
    ]

    monkeypatch.setattr(universe_service, "_fetch_html_tables", lambda url: tables)

    records = universe_service._table_records("https://example.test", ["Symbol", "Security"])

    assert records == [{"Symbol": "BRK.B", "Security": "Berkshire Hathaway"}]


def test_europe_symbols_are_converted_to_yfinance_suffixes() -> None:
    assert universe_service._to_yahoo_europe_symbol("INGA", "Netherlands") == "INGA.AS"
    assert universe_service._to_yahoo_europe_symbol("VOLV B", "Sweden") == "VOLV-B.ST"
    assert universe_service._to_yahoo_europe_symbol("ELUXb", "Sweden") == "ELUX-B.ST"


def test_seed_universe_reports_unique_symbol_count(monkeypatch) -> None:
    seen: list[str] = []

    class FakeRepository:
        def __init__(self, db: object) -> None:
            pass

        def upsert_ticker(
            self,
            symbol: str,
            name: str | None = None,
            exchange: str | None = None,
            region: str | None = None,
            universe: str | None = "manual",
        ) -> SimpleNamespace:
            seen.append(symbol)
            return SimpleNamespace(symbol=symbol)

        def set_setting(self, key: str, value: dict) -> None:
            assert key == "seeded_universes"

        def list_tickers(self, active_only: bool = True) -> list[SimpleNamespace]:
            return [SimpleNamespace(symbol="REMOVED", universe="sp500_seed", is_active=True)]

    monkeypatch.setattr(universe_service, "MarketRepository", FakeRepository)
    monkeypatch.setattr(
        universe_service,
        "_index_seed_sources",
        lambda: {
            "sp500": [{"symbol": "AAPL", "name": "Apple Inc.", "region": "US"}],
            "nasdaq_100": [{"symbol": "MSFT", "name": "Microsoft Corporation", "region": "US"}],
            "stoxx_europe_600": [{"symbol": "INGA.AS", "name": "ING Group", "region": "Europe"}],
        },
    )

    result = universe_service.seed_universe(SimpleNamespace())

    assert result["seeded"] == len(set(seen))
