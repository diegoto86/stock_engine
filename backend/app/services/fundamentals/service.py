from datetime import date
from typing import Any

import yfinance as yf
from pandas import DataFrame
from sqlalchemy.orm import Session

from app.repositories import MarketRepository


def _num(info: dict[str, Any], key: str) -> float | None:
    value = info.get(key)
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _ratio(numerator: float | None, denominator: float | None) -> float | None:
    if numerator is None or denominator in (None, 0):
        return None
    return numerator / denominator


def _statement_value(statement: DataFrame | None, labels: tuple[str, ...], column_index: int = 0) -> float | None:
    if statement is None or statement.empty or column_index >= len(statement.columns):
        return None
    normalized_index = {str(index).strip().lower(): index for index in statement.index}
    for label in labels:
        row = normalized_index.get(label.lower())
        if row is None:
            continue
        value = statement.iloc[statement.index.get_loc(row), column_index]
        try:
            return float(value)
        except (TypeError, ValueError):
            return None
    return None


def _series_from_statement(statement: DataFrame | None, labels: tuple[str, ...]) -> list[float]:
    if statement is None or statement.empty:
        return []
    normalized_index = {str(index).strip().lower(): index for index in statement.index}
    for label in labels:
        row = normalized_index.get(label.lower())
        if row is None:
            continue
        values = []
        for value in statement.loc[row].tolist():
            try:
                values.append(float(value))
            except (TypeError, ValueError):
                continue
        return values
    return []


def _cagr(values: list[float], years: int) -> float | None:
    if len(values) < years + 1:
        return None
    latest = values[0]
    prior = values[years]
    if latest <= 0 or prior <= 0:
        return None
    return (latest / prior) ** (1 / years) - 1


class FundamentalsService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = MarketRepository(db)

    def refresh_symbols(self, symbols: list[str] | None = None, limit: int | None = None) -> dict:
        tickers = (
            [self.repo.upsert_ticker(symbol) for symbol in symbols]
            if symbols
            else self.repo.list_tickers(limit=limit)
        )
        results = [self.refresh_symbol(ticker.symbol) for ticker in tickers]
        self.db.commit()
        return {"refreshed": len(results), "items": results}

    def refresh_symbol(self, symbol: str) -> dict:
        ticker = self.repo.upsert_ticker(symbol)
        yf_ticker = yf.Ticker(symbol)
        info = yf_ticker.info or {}
        income_statement = self._safe_statement(lambda: yf_ticker.financials)
        cashflow = self._safe_statement(lambda: yf_ticker.cashflow)
        balance_sheet = self._safe_statement(lambda: yf_ticker.balance_sheet)

        ticker.name = info.get("shortName") or info.get("longName") or ticker.name
        free_cash_flow = _num(info, "freeCashflow")
        total_revenue = _num(info, "totalRevenue") or _statement_value(income_statement, ("Total Revenue",))
        gross_profit = _statement_value(income_statement, ("Gross Profit",))
        net_income = _statement_value(income_statement, ("Net Income", "Net Income Common Stockholders"))
        operating_income = _statement_value(income_statement, ("Operating Income",))
        interest_expense = _statement_value(income_statement, ("Interest Expense",))
        total_debt = _num(info, "totalDebt") or _statement_value(balance_sheet, ("Total Debt",))
        total_cash = _num(info, "totalCash") or _statement_value(balance_sheet, ("Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"))
        stockholder_equity = _statement_value(balance_sheet, ("Stockholders Equity", "Total Equity Gross Minority Interest"))
        invested_capital = None
        if total_debt is not None and stockholder_equity is not None:
            invested_capital = total_debt + stockholder_equity - (total_cash or 0)
        tax_rate = 0.21
        nopat = None if operating_income is None else operating_income * (1 - tax_rate)
        capex = _statement_value(cashflow, ("Capital Expenditure", "Capital Expenditures"))
        cashflow_from_operations = _statement_value(cashflow, ("Operating Cash Flow", "Total Cash From Operating Activities"))
        statement_fcf = None
        if cashflow_from_operations is not None and capex is not None:
            statement_fcf = cashflow_from_operations + capex
        free_cash_flow = free_cash_flow if free_cash_flow is not None else statement_fcf

        values = {
            "market_cap": _num(info, "marketCap"),
            "sector": info.get("sector"),
            "industry": info.get("industry"),
            "revenue_growth": _num(info, "revenueGrowth"),
            "earnings_growth": _num(info, "earningsGrowth"),
            "revenue_cagr_3y": _cagr(_series_from_statement(income_statement, ("Total Revenue",)), 3),
            "revenue_cagr_5y": _cagr(_series_from_statement(income_statement, ("Total Revenue",)), 5),
            "eps_cagr_3y": _cagr(_series_from_statement(income_statement, ("Diluted EPS", "Basic EPS")), 3),
            "eps_cagr_5y": _cagr(_series_from_statement(income_statement, ("Diluted EPS", "Basic EPS")), 5),
            "fcf_cagr_3y": _cagr(self._free_cash_flow_series(cashflow), 3),
            "fcf_cagr_5y": _cagr(self._free_cash_flow_series(cashflow), 5),
            "gross_margin": _num(info, "grossMargins") or _ratio(gross_profit, total_revenue),
            "net_margin": _num(info, "profitMargins") or _ratio(net_income, total_revenue),
            "operating_margin": _num(info, "operatingMargins"),
            "trailing_pe": _num(info, "trailingPE"),
            "forward_pe": _num(info, "forwardPE"),
            "price_to_book": _num(info, "priceToBook"),
            "enterprise_value": _num(info, "enterpriseValue"),
            "enterprise_to_ebitda": _num(info, "enterpriseToEbitda"),
            "debt_to_equity": _num(info, "debtToEquity"),
            "total_debt": total_debt,
            "total_cash": total_cash,
            "ebitda": _num(info, "ebitda"),
            "total_revenue": total_revenue,
            "free_cash_flow": free_cash_flow,
            "free_cash_flow_margin": _ratio(free_cash_flow, total_revenue),
            "current_ratio": _num(info, "currentRatio"),
            "interest_coverage": self._interest_coverage(operating_income, interest_expense),
            "free_cash_flow_positive": None if free_cash_flow is None else free_cash_flow > 0,
            "return_on_equity": _num(info, "returnOnEquity"),
            "return_on_invested_capital": _ratio(nopat, invested_capital),
            "raw": {key: info.get(key) for key in sorted(info.keys())[:200]},
        }
        self.repo.upsert_fundamental(ticker.id, date.today(), values)
        self.repo.upsert_company(
            ticker.id,
            {
                "sector": values["sector"],
                "industry": values["industry"],
                "country": info.get("country"),
                "website": info.get("website"),
            },
        )
        return {"symbol": ticker.symbol, "status": "ok", "fields_found": sum(v is not None for v in values.values())}

    def _safe_statement(self, loader: Any) -> DataFrame | None:
        try:
            statement = loader()
        except Exception:
            return None
        return statement if isinstance(statement, DataFrame) else None

    def _free_cash_flow_series(self, cashflow: DataFrame | None) -> list[float]:
        operating = _series_from_statement(cashflow, ("Operating Cash Flow", "Total Cash From Operating Activities"))
        capex = _series_from_statement(cashflow, ("Capital Expenditure", "Capital Expenditures"))
        values = []
        for operating_value, capex_value in zip(operating, capex, strict=False):
            values.append(operating_value + capex_value)
        return values

    def _interest_coverage(self, operating_income: float | None, interest_expense: float | None) -> float | None:
        if operating_income is None or interest_expense in (None, 0):
            return None
        return operating_income / abs(interest_expense)
