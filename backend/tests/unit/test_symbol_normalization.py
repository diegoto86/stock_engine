from app.services.symbols.service import normalize_symbol


def test_normalize_symbol_strips_common_input_noise() -> None:
    assert normalize_symbol(" $aapl ") == "AAPL"
    assert normalize_symbol("NASDAQ:msft") == "MSFT"


def test_normalize_symbol_maps_common_yfinance_class_aliases() -> None:
    assert normalize_symbol("brk.b") == "BRK-B"
    assert normalize_symbol("BRK/B") == "BRK-B"
    assert normalize_symbol("brk b") == "BRK-B"


def test_normalize_symbol_preserves_exchange_suffixes() -> None:
    assert normalize_symbol("asml.as") == "ASML.AS"
    assert normalize_symbol("novo-b.co") == "NOVO-B.CO"
