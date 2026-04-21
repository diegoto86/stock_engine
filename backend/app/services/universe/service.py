import re
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from app.models import FundamentalSnapshot, NewsEvent, PriceBarDaily, ScoreSnapshot, TechnicalSnapshot, Ticker
from app.repositories import MarketRepository
from app.services.data_quality.service import DataQualityService

SP500_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
NASDAQ_100_URL = "https://en.wikipedia.org/wiki/Nasdaq-100"
STOXX_EUROPE_600_URL = "https://en.wikipedia.org/wiki/STOXX_Europe_600"

INDEX_UNIVERSES = ["sp500", "nasdaq_100", "stoxx_europe_600", "manual_watchlist"]
MANAGED_UNIVERSES = {
    "nasdaq_100",
    "sp500",
    "sp500_seed",
    "stoxx_europe_600",
    "europe_large_cap",
}

EUROPE_YAHOO_SUFFIX_BY_COUNTRY = {
    "Austria": ".VI",
    "Belgium": ".BR",
    "Czech Republic": ".PR",
    "Denmark": ".CO",
    "Finland": ".HE",
    "France": ".PA",
    "Germany": ".DE",
    "Greece": ".AT",
    "Ireland": ".IR",
    "Italy": ".MI",
    "Luxembourg": ".AS",
    "Netherlands": ".AS",
    "Norway": ".OL",
    "Poland": ".WA",
    "Portugal": ".LS",
    "Spain": ".MC",
    "Sweden": ".ST",
    "Switzerland": ".SW",
    "United Kingdom": ".L",
}


NASDAQ_100 = [
    "AAPL",
    "ABNB",
    "ADBE",
    "ADI",
    "ADP",
    "ADSK",
    "AEP",
    "AMAT",
    "AMD",
    "AMGN",
    "AMZN",
    "APP",
    "ARM",
    "ASML",
    "AVGO",
    "AXON",
    "AZN",
    "BIIB",
    "BKNG",
    "BKR",
    "CCEP",
    "CDNS",
    "CDW",
    "CEG",
    "CHTR",
    "CMCSA",
    "COST",
    "CPRT",
    "CRWD",
    "CSCO",
    "CSGP",
    "CSX",
    "CTAS",
    "CTSH",
    "DASH",
    "DDOG",
    "DXCM",
    "EA",
    "EXC",
    "FANG",
    "FAST",
    "FTNT",
    "GEHC",
    "GFS",
    "GILD",
    "GOOG",
    "GOOGL",
    "HON",
    "IDXX",
    "INTC",
    "INTU",
    "ISRG",
    "KDP",
    "KHC",
    "KLAC",
    "LIN",
    "LRCX",
    "MAR",
    "MCHP",
    "MDB",
    "MDLZ",
    "MELI",
    "META",
    "MNST",
    "MRVL",
    "MSFT",
    "MSTR",
    "MU",
    "NFLX",
    "NVDA",
    "NXPI",
    "ODFL",
    "ON",
    "ORLY",
    "PANW",
    "PAYX",
    "PCAR",
    "PDD",
    "PEP",
    "PLTR",
    "PYPL",
    "QCOM",
    "REGN",
    "ROP",
    "ROST",
    "SBUX",
    "SNPS",
    "TEAM",
    "TMUS",
    "TSLA",
    "TTD",
    "TTWO",
    "TXN",
    "VRSK",
    "VRTX",
    "WBD",
    "WDAY",
    "WMT",
    "XEL",
    "ZS",
]

SP500_SAMPLE = [
    "ABBV",
    "ABT",
    "ACN",
    "AFL",
    "AIG",
    "ALL",
    "AMT",
    "APD",
    "APH",
    "AXP",
    "BA",
    "BAC",
    "BDX",
    "BLK",
    "BMY",
    "BRK-B",
    "BSX",
    "BX",
    "C",
    "CAT",
    "CB",
    "CI",
    "CL",
    "CMG",
    "COF",
    "COP",
    "CRM",
    "CVS",
    "CVX",
    "DE",
    "DHR",
    "DIS",
    "DUK",
    "ELV",
    "EMR",
    "ETN",
    "GE",
    "GM",
    "GS",
    "HD",
    "HUM",
    "IBM",
    "ICE",
    "JNJ",
    "JPM",
    "KO",
    "LLY",
    "LOW",
    "LMT",
    "MA",
    "MCD",
    "MDT",
    "MO",
    "MRK",
    "MS",
    "NEE",
    "NKE",
    "NOW",
    "ORCL",
    "PFE",
    "PG",
    "PGR",
    "PM",
    "RTX",
    "SCHW",
    "SLB",
    "SO",
    "SPGI",
    "SYK",
    "T",
    "TGT",
    "TJX",
    "TMO",
    "TRV",
    "UBER",
    "UNH",
    "UNP",
    "UPS",
    "USB",
    "V",
    "VZ",
    "WFC",
    "WM",
    "XOM",
    "EOG",
]

EUROPE_LARGE_CAPS = [
    "AD.AS",
    "ADS.DE",
    "ADYEN.AS",
    "AIR.PA",
    "ALV.DE",
    "ASML.AS",
    "AZN.L",
    "BARC.L",
    "BAS.DE",
    "BBVA.MC",
    "BMW.DE",
    "BN.PA",
    "BNP.PA",
    "BP.L",
    "CS.PA",
    "DBK.DE",
    "DGE.L",
    "DHL.DE",
    "DTE.DE",
    "ENEL.MI",
    "ENI.MI",
    "GSK.L",
    "HEIA.AS",
    "HSBA.L",
    "IBE.MC",
    "INGA.AS",
    "ISP.MI",
    "ITX.MC",
    "LLOY.L",
    "MC.PA",
    "MUV2.DE",
    "NESN.SW",
    "NOVO-B.CO",
    "NOVN.SW",
    "OR.PA",
    "PRX.AS",
    "REL.L",
    "RI.PA",
    "RIO.L",
    "RMS.PA",
    "ROG.SW",
    "SAN.MC",
    "SAN.PA",
    "SAP.DE",
    "SHEL.L",
    "SIE.DE",
    "SU.PA",
    "TTE.PA",
    "ULVR.L",
    "VOD.L",
]


def seed_universe(db: Session, watchlist_path: Path | None = None) -> dict[str, object]:
    repo = MarketRepository(db)
    seeded_symbols: set[str] = set()
    seed_sources = _index_seed_sources()
    for universe in ["sp500", "nasdaq_100", "stoxx_europe_600"]:
        for row in seed_sources[universe]:
            symbol = row["symbol"]
            repo.upsert_ticker(
                symbol,
                name=row.get("name"),
                universe=universe,
                region=row.get("region"),
            )
            seeded_symbols.add(symbol)

    if watchlist_path and watchlist_path.exists():
        for line in watchlist_path.read_text(encoding="utf-8").splitlines():
            symbol = line.strip().upper()
            if not symbol or symbol.startswith("#"):
                continue
            repo.upsert_ticker(symbol, universe="manual_watchlist")
            seeded_symbols.add(symbol)

    for ticker in repo.list_tickers(active_only=True):
        if ticker.universe in MANAGED_UNIVERSES and ticker.symbol not in seeded_symbols:
            ticker.is_active = False

    repo.set_setting(
        "seeded_universes",
        {"universes": INDEX_UNIVERSES},
    )
    return {
        "seeded": len(seeded_symbols),
        "universes": INDEX_UNIVERSES,
    }


def universe_summary(db: Session) -> dict[str, object]:
    repo = MarketRepository(db)
    tickers = repo.list_tickers(limit=None)
    quality = DataQualityService(db)
    acceptable = 0
    for ticker in tickers:
        if quality.evaluate_symbol(ticker.symbol)["is_acceptable"]:
            acceptable += 1

    by_universe = {
        universe: count
        for universe, count in db.execute(
            select(Ticker.universe, func.count(Ticker.id))
            .where(Ticker.is_active.is_(True))
            .group_by(Ticker.universe)
            .order_by(Ticker.universe)
        )
    }
    return {
        "total_active": len(tickers),
        "by_universe": by_universe,
        "funnel": {
            "universe": len(tickers),
            "with_price_data": _active_distinct_ticker_count(db, PriceBarDaily.ticker_id),
            "with_fundamentals": _active_distinct_ticker_count(db, FundamentalSnapshot.ticker_id),
            "with_technicals": _active_distinct_ticker_count(db, TechnicalSnapshot.ticker_id),
            "with_news": _active_distinct_ticker_count(db, NewsEvent.ticker_id),
            "with_scores": _active_distinct_ticker_count(db, ScoreSnapshot.ticker_id),
            "data_quality_acceptable": acceptable,
        },
        "symbols": [
            {
                "symbol": ticker.symbol,
                "name": ticker.name,
                "region": ticker.region,
                "universe": ticker.universe,
            }
            for ticker in tickers
        ],
    }


def _active_distinct_ticker_count(db: Session, column: object) -> int:
    return int(
        db.scalar(
            select(func.count(distinct(column)))
            .join(Ticker, Ticker.id == column)
            .where(Ticker.is_active.is_(True))
        )
        or 0
    )


@lru_cache(maxsize=1)
def _index_seed_sources() -> dict[str, list[dict[str, str | None]]]:
    sp500 = _fetch_sp500_constituents()
    nasdaq = _fetch_nasdaq_100_constituents()
    europe = _fetch_stoxx_europe_600_constituents()
    return {
        "sp500": sp500 or _static_constituents(SP500_SAMPLE, "US"),
        "nasdaq_100": nasdaq or _static_constituents(NASDAQ_100, "US"),
        "stoxx_europe_600": europe or _static_constituents(EUROPE_LARGE_CAPS, "Europe"),
    }


def _static_constituents(symbols: list[str], region: str) -> list[dict[str, str | None]]:
    return [{"symbol": symbol, "name": None, "region": region} for symbol in symbols]


def _fetch_sp500_constituents() -> list[dict[str, str | None]]:
    rows = _table_records(SP500_URL, required_columns=["Symbol", "Security"])
    return [
        {
            "symbol": _clean_us_index_symbol(row["Symbol"]),
            "name": row.get("Security"),
            "region": "US",
        }
        for row in rows
        if row.get("Symbol")
    ]


def _fetch_nasdaq_100_constituents() -> list[dict[str, str | None]]:
    rows = _table_records(NASDAQ_100_URL, required_columns=["Ticker", "Company"])
    return [
        {
            "symbol": _clean_us_index_symbol(row["Ticker"]),
            "name": row.get("Company"),
            "region": "US",
        }
        for row in rows
        if row.get("Ticker")
    ]


def _fetch_stoxx_europe_600_constituents() -> list[dict[str, str | None]]:
    rows = _table_records(STOXX_EUROPE_600_URL, required_columns=["Ticker", "Company", "Country"])
    return [
        {
            "symbol": _to_yahoo_europe_symbol(row["Ticker"], row.get("Country")),
            "name": row.get("Company"),
            "region": "Europe",
        }
        for row in rows
        if row.get("Ticker") and row.get("Country")
    ]


def _table_records(url: str, required_columns: list[str]) -> list[dict[str, str]]:
    try:
        tables = _fetch_html_tables(url)
    except Exception:
        return []

    for table in tables:
        if not table:
            continue
        headers = [_normalize_cell(header) for header in table[0]]
        if all(column in headers for column in required_columns):
            records = []
            for row in table[1:]:
                if len(row) < len(headers):
                    continue
                record = {
                    header: _normalize_cell(value)
                    for header, value in zip(headers, row, strict=False)
                    if header
                }
                records.append(record)
            return records
    return []


def _fetch_html_tables(url: str) -> list[list[list[str]]]:
    request = Request(url, headers={"User-Agent": "stock-engine/0.1 local research tool"})
    with urlopen(request, timeout=20) as response:
        html = response.read().decode("utf-8", errors="ignore")
    parser = _TableParser()
    parser.feed(html)
    return parser.tables


def _normalize_cell(value: str) -> str:
    return " ".join(re.sub(r"\[[^\]]+\]", "", value).split())


def _clean_us_index_symbol(symbol: str) -> str:
    return _normalize_cell(symbol).upper().replace(".", "-")


def _to_yahoo_europe_symbol(symbol: str, country: str | None) -> str:
    raw = _normalize_cell(symbol)
    raw = re.sub(r"^([A-Z0-9]+)([ab])$", r"\1-\2", raw)
    base = raw.upper().replace(" ", "-").replace(".", "-")
    if "." in base:
        return base
    suffix = EUROPE_YAHOO_SUFFIX_BY_COUNTRY.get(country or "")
    return f"{base}{suffix}" if suffix else base


class _TableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tables: list[list[list[str]]] = []
        self._in_table = False
        self._in_cell = False
        self._rows: list[list[str]] = []
        self._row: list[str] = []
        self._cell_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self._in_table = True
            self._rows = []
        elif self._in_table and tag == "tr":
            self._row = []
        elif self._in_table and tag in {"td", "th"}:
            self._in_cell = True
            self._cell_parts = []

    def handle_data(self, data: str) -> None:
        if self._in_cell:
            self._cell_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._in_table and tag in {"td", "th"} and self._in_cell:
            self._row.append(_normalize_cell("".join(self._cell_parts)))
            self._in_cell = False
        elif self._in_table and tag == "tr":
            if self._row:
                self._rows.append(self._row)
        elif self._in_table and tag == "table":
            if self._rows:
                self.tables.append(self._rows)
            self._in_table = False
