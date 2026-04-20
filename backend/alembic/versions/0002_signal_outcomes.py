"""Add signal outcomes.

Revision ID: 0002_signal_outcomes
Revises: 0001_initial_mvp_schema
Create Date: 2026-04-20
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_signal_outcomes"
down_revision: str | None = "0001_initial_mvp_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "signal_outcomes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("ticker_id", sa.Integer(), sa.ForeignKey("tickers.id"), nullable=False),
        sa.Column("score_snapshot_id", sa.Integer(), sa.ForeignKey("score_snapshots.id")),
        sa.Column("signal_date", sa.Date(), nullable=False),
        sa.Column("horizon_days", sa.Integer(), nullable=False),
        sa.Column("entry_date", sa.Date(), nullable=False),
        sa.Column("exit_date", sa.Date(), nullable=False),
        sa.Column("entry_price", sa.Float(), nullable=False),
        sa.Column("exit_price", sa.Float(), nullable=False),
        sa.Column("forward_return", sa.Float(), nullable=False),
        sa.Column("composite_score", sa.Float(), nullable=False),
        sa.Column("action_label", sa.String(length=32), nullable=False),
        sa.Column("details", sa.JSON()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.UniqueConstraint("ticker_id", "signal_date", "horizon_days", name="uq_signal_outcome"),
    )
    op.create_index("ix_signal_outcomes_ticker_id", "signal_outcomes", ["ticker_id"])
    op.create_index("ix_signal_outcomes_score_snapshot_id", "signal_outcomes", ["score_snapshot_id"])
    op.create_index("ix_signal_outcomes_signal_date", "signal_outcomes", ["signal_date"])
    op.create_index("ix_signal_outcomes_horizon_days", "signal_outcomes", ["horizon_days"])
    op.create_index("ix_signal_outcomes_action_label", "signal_outcomes", ["action_label"])


def downgrade() -> None:
    op.drop_table("signal_outcomes")
