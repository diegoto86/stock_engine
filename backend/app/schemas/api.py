from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class TickerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    symbol: str
    name: str | None = None
    exchange: str | None = None
    region: str | None = None
    universe: str
    is_active: bool


class PriceBarRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    date: date
    open: float | None = None
    high: float | None = None
    low: float | None = None
    close: float | None = None
    adjusted_close: float | None = None
    volume: int | None = None


class FundamentalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    snapshot_date: date
    market_cap: float | None = None
    sector: str | None = None
    industry: str | None = None
    revenue_growth: float | None = None
    earnings_growth: float | None = None
    revenue_cagr_3y: float | None = None
    revenue_cagr_5y: float | None = None
    eps_cagr_3y: float | None = None
    eps_cagr_5y: float | None = None
    fcf_cagr_3y: float | None = None
    fcf_cagr_5y: float | None = None
    gross_margin: float | None = None
    net_margin: float | None = None
    operating_margin: float | None = None
    trailing_pe: float | None = None
    forward_pe: float | None = None
    price_to_book: float | None = None
    enterprise_to_ebitda: float | None = None
    debt_to_equity: float | None = None
    total_debt: float | None = None
    total_cash: float | None = None
    ebitda: float | None = None
    total_revenue: float | None = None
    free_cash_flow: float | None = None
    free_cash_flow_margin: float | None = None
    current_ratio: float | None = None
    interest_coverage: float | None = None
    free_cash_flow_positive: bool | None = None
    return_on_equity: float | None = None
    return_on_invested_capital: float | None = None


class TechnicalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    snapshot_date: date
    close: float | None = None
    rsi_14_daily: float | None = None
    rsi_14_weekly: float | None = None
    sma_20: float | None = None
    sma_50: float | None = None
    sma_200: float | None = None
    distance_to_sma50: float | None = None
    price_above_sma200: bool | None = None
    avg_20d_volume: float | None = None
    relative_volume: float | None = None
    drawdown_3m: float | None = None
    drawdown_6m: float | None = None


class NewsRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    published_at: datetime | None = None
    headline: str
    summary: str | None = None
    source: str | None = None
    source_url: str
    context_label: str


class ScoreRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    snapshot_date: date
    fundamental_score: float
    technical_score: float
    context_score: float
    composite_score: float
    fundamental_score_v2: float | None = None
    fundamental_components_v2: dict[str, Any] | None = None
    data_quality_flag: str | None = None
    data_quality_penalty: float | None = None
    action_label: str
    reasons: list[str]


class TradePlanRead(BaseModel):
    entry_low: float
    entry_high: float
    exit_low: float
    exit_high: float
    basis: str


class OpportunityRead(BaseModel):
    ticker: TickerRead
    score: ScoreRead
    trade_plan: TradePlanRead | None = None



class StockDetailRead(BaseModel):
    ticker: TickerRead
    latest_score: ScoreRead | None = None
    latest_fundamental: FundamentalRead | None = None
    latest_technical: TechnicalRead | None = None
    recent_news: list[NewsRead]
    recent_prices: list[PriceBarRead]


class ReportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    report_type: str
    generated_at: datetime
    json_path: str
    html_path: str
    summary: dict[str, Any]


class BacktestResultRead(BaseModel):
    run_id: int
    symbol: str | None = None
    strategy_name: str
    total_return: float | None = None
    win_rate: float | None = None
    max_drawdown: float | None = None
    trade_count: int
    average_trade_duration: float | None = None
    details: dict[str, Any] | None = None


class RefreshRequest(BaseModel):
    symbols: list[str] | None = None
    period: str = "2y"
    limit: int | None = None


class SeedUniverseResponse(BaseModel):
    seeded: int
    universes: list[str]


class JobResponse(BaseModel):
    status: str
    job: str
    message: str
    report_id: int | None = None


class SettingsRead(BaseModel):
    app_name: str
    environment: str
    api_prefix: str
    database_url_configured: bool
    finnhub_configured: bool
    smtp_configured: bool
    data_dir: str


class DataQualityRead(BaseModel):
    symbol: str
    completeness_score: float
    staleness_days: dict[str, int | None]
    consistency_flags: list[str]
    is_acceptable: bool
