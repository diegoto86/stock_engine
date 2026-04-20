"""Initial MVP schema.

Revision ID: 0001_initial_mvp_schema
Revises:
Create Date: 2026-04-20
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_mvp_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tickers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=255)),
        sa.Column("exchange", sa.String(length=64)),
        sa.Column("region", sa.String(length=64)),
        sa.Column("universe", sa.String(length=64), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_tickers_symbol", "tickers", ["symbol"], unique=True)

    op.create_table(
        "companies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("ticker_id", sa.Integer(), sa.ForeignKey("tickers.id"), nullable=False),
        sa.Column("sector", sa.String(length=128)),
        sa.Column("industry", sa.String(length=255)),
        sa.Column("country", sa.String(length=64)),
        sa.Column("website", sa.String(length=255)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_companies_ticker_id", "companies", ["ticker_id"], unique=True)

    for table_name, date_column in (
        ("price_bars_daily", "date"),
        ("price_bars_weekly", "week_start"),
    ):
        op.create_table(
            table_name,
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("ticker_id", sa.Integer(), sa.ForeignKey("tickers.id"), nullable=False),
            sa.Column(date_column, sa.Date(), nullable=False),
            sa.Column("open", sa.Float()),
            sa.Column("high", sa.Float()),
            sa.Column("low", sa.Float()),
            sa.Column("close", sa.Float()),
            sa.Column("adjusted_close", sa.Float()),
            sa.Column("volume", sa.Integer()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
            sa.UniqueConstraint("ticker_id", date_column, name=f"uq_{'daily' if table_name.endswith('daily') else 'weekly'}_ticker_{'date' if date_column == 'date' else 'week'}"),
        )
        op.create_index(f"ix_{table_name}_ticker_id", table_name, ["ticker_id"])
        op.create_index(f"ix_{table_name}_{date_column}", table_name, [date_column])

    op.create_table(
        "fundamental_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("ticker_id", sa.Integer(), sa.ForeignKey("tickers.id"), nullable=False),
        sa.Column("snapshot_date", sa.Date(), nullable=False),
        sa.Column("market_cap", sa.Float()),
        sa.Column("sector", sa.String(length=128)),
        sa.Column("industry", sa.String(length=255)),
        sa.Column("revenue_growth", sa.Float()),
        sa.Column("earnings_growth", sa.Float()),
        sa.Column("operating_margin", sa.Float()),
        sa.Column("trailing_pe", sa.Float()),
        sa.Column("forward_pe", sa.Float()),
        sa.Column("price_to_book", sa.Float()),
        sa.Column("debt_to_equity", sa.Float()),
        sa.Column("free_cash_flow_positive", sa.Boolean()),
        sa.Column("return_on_equity", sa.Float()),
        sa.Column("raw", sa.JSON()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("ticker_id", "snapshot_date", name="uq_fundamental_ticker_date"),
    )
    op.create_index("ix_fundamental_snapshots_ticker_id", "fundamental_snapshots", ["ticker_id"])
    op.create_index("ix_fundamental_snapshots_snapshot_date", "fundamental_snapshots", ["snapshot_date"])

    op.create_table(
        "technical_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("ticker_id", sa.Integer(), sa.ForeignKey("tickers.id"), nullable=False),
        sa.Column("snapshot_date", sa.Date(), nullable=False),
        sa.Column("close", sa.Float()),
        sa.Column("rsi_14_daily", sa.Float()),
        sa.Column("rsi_14_weekly", sa.Float()),
        sa.Column("sma_20", sa.Float()),
        sa.Column("sma_50", sa.Float()),
        sa.Column("sma_200", sa.Float()),
        sa.Column("distance_to_sma50", sa.Float()),
        sa.Column("price_above_sma200", sa.Boolean()),
        sa.Column("avg_20d_volume", sa.Float()),
        sa.Column("relative_volume", sa.Float()),
        sa.Column("drawdown_3m", sa.Float()),
        sa.Column("drawdown_6m", sa.Float()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("ticker_id", "snapshot_date", name="uq_technical_ticker_date"),
    )
    op.create_index("ix_technical_snapshots_ticker_id", "technical_snapshots", ["ticker_id"])
    op.create_index("ix_technical_snapshots_snapshot_date", "technical_snapshots", ["snapshot_date"])

    op.create_table(
        "news_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("ticker_id", sa.Integer(), sa.ForeignKey("tickers.id"), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("headline", sa.String(length=500), nullable=False),
        sa.Column("summary", sa.Text()),
        sa.Column("source", sa.String(length=128)),
        sa.Column("source_url", sa.String(length=1000), nullable=False),
        sa.Column("context_label", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("ticker_id", "source_url", name="uq_news_ticker_url"),
    )
    op.create_index("ix_news_events_ticker_id", "news_events", ["ticker_id"])
    op.create_index("ix_news_events_published_at", "news_events", ["published_at"])

    op.create_table(
        "score_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("ticker_id", sa.Integer(), sa.ForeignKey("tickers.id"), nullable=False),
        sa.Column("snapshot_date", sa.Date(), nullable=False),
        sa.Column("fundamental_score", sa.Float(), nullable=False),
        sa.Column("technical_score", sa.Float(), nullable=False),
        sa.Column("context_score", sa.Float(), nullable=False),
        sa.Column("composite_score", sa.Float(), nullable=False),
        sa.Column("action_label", sa.String(length=32), nullable=False),
        sa.Column("reasons", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("ticker_id", "snapshot_date", name="uq_score_ticker_date"),
    )
    op.create_index("ix_score_snapshots_ticker_id", "score_snapshots", ["ticker_id"])
    op.create_index("ix_score_snapshots_snapshot_date", "score_snapshots", ["snapshot_date"])
    op.create_index("ix_score_snapshots_composite_score", "score_snapshots", ["composite_score"])
    op.create_index("ix_score_snapshots_action_label", "score_snapshots", ["action_label"])

    op.create_table(
        "reports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("report_type", sa.String(length=32), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("json_path", sa.String(length=500), nullable=False),
        sa.Column("html_path", sa.String(length=500), nullable=False),
        sa.Column("summary", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_reports_report_type", "reports", ["report_type"])
    op.create_index("ix_reports_generated_at", "reports", ["generated_at"])

    op.create_table(
        "backtest_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("ticker_id", sa.Integer(), sa.ForeignKey("tickers.id")),
        sa.Column("strategy_name", sa.String(length=128), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_backtest_runs_ticker_id", "backtest_runs", ["ticker_id"])

    op.create_table(
        "backtest_results",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("run_id", sa.Integer(), sa.ForeignKey("backtest_runs.id"), nullable=False),
        sa.Column("total_return", sa.Float()),
        sa.Column("win_rate", sa.Float()),
        sa.Column("max_drawdown", sa.Float()),
        sa.Column("trade_count", sa.Integer(), nullable=False),
        sa.Column("average_trade_duration", sa.Float()),
        sa.Column("details", sa.JSON()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_backtest_results_run_id", "backtest_results", ["run_id"])

    op.create_table(
        "job_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("job_name", sa.String(length=128), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("message", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_job_runs_job_name", "job_runs", ["job_name"])

    op.create_table(
        "app_settings",
        sa.Column("key", sa.String(length=128), primary_key=True),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )


def downgrade() -> None:
    for table in (
        "app_settings",
        "job_runs",
        "backtest_results",
        "backtest_runs",
        "reports",
        "score_snapshots",
        "news_events",
        "technical_snapshots",
        "fundamental_snapshots",
        "price_bars_weekly",
        "price_bars_daily",
        "companies",
        "tickers",
    ):
        op.drop_table(table)
