from datetime import date, datetime

from sqlalchemy import BigInteger, Boolean, Date, DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.db.session import Base


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Ticker(Base, TimestampMixin):
    __tablename__ = "tickers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str | None] = mapped_column(String(255))
    exchange: Mapped[str | None] = mapped_column(String(64))
    region: Mapped[str | None] = mapped_column(String(64))
    universe: Mapped[str] = mapped_column(String(64), default="manual")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    company: Mapped["Company | None"] = relationship(back_populates="ticker", uselist=False)


class Company(Base, TimestampMixin):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticker_id: Mapped[int] = mapped_column(ForeignKey("tickers.id"), unique=True, index=True)
    sector: Mapped[str | None] = mapped_column(String(128))
    industry: Mapped[str | None] = mapped_column(String(255))
    country: Mapped[str | None] = mapped_column(String(64))
    website: Mapped[str | None] = mapped_column(String(255))

    ticker: Mapped[Ticker] = relationship(back_populates="company")


class PriceBarDaily(Base, TimestampMixin):
    __tablename__ = "price_bars_daily"
    __table_args__ = (UniqueConstraint("ticker_id", "date", name="uq_daily_ticker_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticker_id: Mapped[int] = mapped_column(ForeignKey("tickers.id"), index=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    open: Mapped[float | None] = mapped_column(Float)
    high: Mapped[float | None] = mapped_column(Float)
    low: Mapped[float | None] = mapped_column(Float)
    close: Mapped[float | None] = mapped_column(Float)
    adjusted_close: Mapped[float | None] = mapped_column(Float)
    volume: Mapped[int | None] = mapped_column(BigInteger)


class PriceBarWeekly(Base, TimestampMixin):
    __tablename__ = "price_bars_weekly"
    __table_args__ = (UniqueConstraint("ticker_id", "week_start", name="uq_weekly_ticker_week"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticker_id: Mapped[int] = mapped_column(ForeignKey("tickers.id"), index=True)
    week_start: Mapped[date] = mapped_column(Date, index=True)
    open: Mapped[float | None] = mapped_column(Float)
    high: Mapped[float | None] = mapped_column(Float)
    low: Mapped[float | None] = mapped_column(Float)
    close: Mapped[float | None] = mapped_column(Float)
    adjusted_close: Mapped[float | None] = mapped_column(Float)
    volume: Mapped[int | None] = mapped_column(BigInteger)


class FundamentalSnapshot(Base, TimestampMixin):
    __tablename__ = "fundamental_snapshots"
    __table_args__ = (UniqueConstraint("ticker_id", "snapshot_date", name="uq_fundamental_ticker_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticker_id: Mapped[int] = mapped_column(ForeignKey("tickers.id"), index=True)
    snapshot_date: Mapped[date] = mapped_column(Date, index=True)
    market_cap: Mapped[float | None] = mapped_column(Float)
    sector: Mapped[str | None] = mapped_column(String(128))
    industry: Mapped[str | None] = mapped_column(String(255))
    revenue_growth: Mapped[float | None] = mapped_column(Float)
    earnings_growth: Mapped[float | None] = mapped_column(Float)
    revenue_cagr_3y: Mapped[float | None] = mapped_column(Float)
    revenue_cagr_5y: Mapped[float | None] = mapped_column(Float)
    eps_cagr_3y: Mapped[float | None] = mapped_column(Float)
    eps_cagr_5y: Mapped[float | None] = mapped_column(Float)
    fcf_cagr_3y: Mapped[float | None] = mapped_column(Float)
    fcf_cagr_5y: Mapped[float | None] = mapped_column(Float)
    gross_margin: Mapped[float | None] = mapped_column(Float)
    net_margin: Mapped[float | None] = mapped_column(Float)
    operating_margin: Mapped[float | None] = mapped_column(Float)
    trailing_pe: Mapped[float | None] = mapped_column(Float)
    forward_pe: Mapped[float | None] = mapped_column(Float)
    price_to_book: Mapped[float | None] = mapped_column(Float)
    enterprise_value: Mapped[float | None] = mapped_column(Float)
    enterprise_to_ebitda: Mapped[float | None] = mapped_column(Float)
    debt_to_equity: Mapped[float | None] = mapped_column(Float)
    total_debt: Mapped[float | None] = mapped_column(Float)
    total_cash: Mapped[float | None] = mapped_column(Float)
    ebitda: Mapped[float | None] = mapped_column(Float)
    total_revenue: Mapped[float | None] = mapped_column(Float)
    free_cash_flow: Mapped[float | None] = mapped_column(Float)
    free_cash_flow_margin: Mapped[float | None] = mapped_column(Float)
    current_ratio: Mapped[float | None] = mapped_column(Float)
    interest_coverage: Mapped[float | None] = mapped_column(Float)
    free_cash_flow_positive: Mapped[bool | None] = mapped_column(Boolean)
    return_on_equity: Mapped[float | None] = mapped_column(Float)
    return_on_invested_capital: Mapped[float | None] = mapped_column(Float)
    raw: Mapped[dict | None] = mapped_column(JSON)


class TechnicalSnapshot(Base, TimestampMixin):
    __tablename__ = "technical_snapshots"
    __table_args__ = (UniqueConstraint("ticker_id", "snapshot_date", name="uq_technical_ticker_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticker_id: Mapped[int] = mapped_column(ForeignKey("tickers.id"), index=True)
    snapshot_date: Mapped[date] = mapped_column(Date, index=True)
    close: Mapped[float | None] = mapped_column(Float)
    rsi_14_daily: Mapped[float | None] = mapped_column(Float)
    rsi_14_weekly: Mapped[float | None] = mapped_column(Float)
    sma_20: Mapped[float | None] = mapped_column(Float)
    sma_50: Mapped[float | None] = mapped_column(Float)
    sma_200: Mapped[float | None] = mapped_column(Float)
    distance_to_sma50: Mapped[float | None] = mapped_column(Float)
    price_above_sma200: Mapped[bool | None] = mapped_column(Boolean)
    avg_20d_volume: Mapped[float | None] = mapped_column(Float)
    relative_volume: Mapped[float | None] = mapped_column(Float)
    drawdown_3m: Mapped[float | None] = mapped_column(Float)
    drawdown_6m: Mapped[float | None] = mapped_column(Float)
    momentum_1m: Mapped[float | None] = mapped_column(Float)
    momentum_3m: Mapped[float | None] = mapped_column(Float)
    momentum_6m: Mapped[float | None] = mapped_column(Float)
    volatility_20d: Mapped[float | None] = mapped_column(Float)


class NewsEvent(Base, TimestampMixin):
    __tablename__ = "news_events"
    __table_args__ = (UniqueConstraint("ticker_id", "source_url", name="uq_news_ticker_url"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticker_id: Mapped[int] = mapped_column(ForeignKey("tickers.id"), index=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    headline: Mapped[str] = mapped_column(String(500))
    summary: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str | None] = mapped_column(String(128))
    source_url: Mapped[str] = mapped_column(String(1000))
    context_label: Mapped[str] = mapped_column(String(32), default="neutral")


class ScoreSnapshot(Base, TimestampMixin):
    __tablename__ = "score_snapshots"
    __table_args__ = (UniqueConstraint("ticker_id", "snapshot_date", name="uq_score_ticker_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticker_id: Mapped[int] = mapped_column(ForeignKey("tickers.id"), index=True)
    snapshot_date: Mapped[date] = mapped_column(Date, index=True)
    fundamental_score: Mapped[float] = mapped_column(Float)
    technical_score: Mapped[float] = mapped_column(Float)
    context_score: Mapped[float] = mapped_column(Float)
    composite_score: Mapped[float] = mapped_column(Float, index=True)
    fundamental_score_v2: Mapped[float | None] = mapped_column(Float)
    fundamental_components_v2: Mapped[dict | None] = mapped_column(JSON)
    data_quality_flag: Mapped[str | None] = mapped_column(String(32))
    data_quality_penalty: Mapped[float | None] = mapped_column(Float)
    action_label: Mapped[str] = mapped_column(String(32), index=True)
    reasons: Mapped[list[str]] = mapped_column(JSON)


class SignalOutcome(Base, TimestampMixin):
    __tablename__ = "signal_outcomes"
    __table_args__ = (UniqueConstraint("ticker_id", "signal_date", "horizon_days", name="uq_signal_outcome"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticker_id: Mapped[int] = mapped_column(ForeignKey("tickers.id"), index=True)
    score_snapshot_id: Mapped[int | None] = mapped_column(ForeignKey("score_snapshots.id"), index=True)
    signal_date: Mapped[date] = mapped_column(Date, index=True)
    horizon_days: Mapped[int] = mapped_column(Integer, index=True)
    entry_date: Mapped[date] = mapped_column(Date)
    exit_date: Mapped[date] = mapped_column(Date)
    entry_price: Mapped[float] = mapped_column(Float)
    exit_price: Mapped[float] = mapped_column(Float)
    forward_return: Mapped[float] = mapped_column(Float)
    composite_score: Mapped[float] = mapped_column(Float)
    action_label: Mapped[str] = mapped_column(String(32), index=True)
    details: Mapped[dict | None] = mapped_column(JSON)


class Report(Base, TimestampMixin):
    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    report_type: Mapped[str] = mapped_column(String(32), index=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    json_path: Mapped[str] = mapped_column(String(500))
    html_path: Mapped[str] = mapped_column(String(500))
    summary: Mapped[dict] = mapped_column(JSON)


class BacktestRun(Base, TimestampMixin):
    __tablename__ = "backtest_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticker_id: Mapped[int | None] = mapped_column(ForeignKey("tickers.id"), index=True)
    strategy_name: Mapped[str] = mapped_column(String(128))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(32), default="completed")


class BacktestResult(Base, TimestampMixin):
    __tablename__ = "backtest_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("backtest_runs.id"), index=True)
    total_return: Mapped[float | None] = mapped_column(Float)
    win_rate: Mapped[float | None] = mapped_column(Float)
    max_drawdown: Mapped[float | None] = mapped_column(Float)
    trade_count: Mapped[int] = mapped_column(Integer, default=0)
    average_trade_duration: Mapped[float | None] = mapped_column(Float)
    details: Mapped[dict | None] = mapped_column(JSON)


class JobRun(Base, TimestampMixin):
    __tablename__ = "job_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_name: Mapped[str] = mapped_column(String(128), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(32))
    message: Mapped[str | None] = mapped_column(Text)


class AppSetting(Base, TimestampMixin):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)
