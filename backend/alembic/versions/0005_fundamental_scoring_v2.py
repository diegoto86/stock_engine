"""Add fundamental scoring v2 fields.

Revision ID: 0005_fund_score_v2
Revises: 0004_tech_momentum_vol
Create Date: 2026-04-21
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_fund_score_v2"
down_revision: str | None = "0004_tech_momentum_vol"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("fundamental_snapshots", sa.Column("revenue_cagr_3y", sa.Float()))
    op.add_column("fundamental_snapshots", sa.Column("revenue_cagr_5y", sa.Float()))
    op.add_column("fundamental_snapshots", sa.Column("eps_cagr_3y", sa.Float()))
    op.add_column("fundamental_snapshots", sa.Column("eps_cagr_5y", sa.Float()))
    op.add_column("fundamental_snapshots", sa.Column("fcf_cagr_3y", sa.Float()))
    op.add_column("fundamental_snapshots", sa.Column("fcf_cagr_5y", sa.Float()))
    op.add_column("fundamental_snapshots", sa.Column("gross_margin", sa.Float()))
    op.add_column("fundamental_snapshots", sa.Column("net_margin", sa.Float()))
    op.add_column("fundamental_snapshots", sa.Column("enterprise_value", sa.Float()))
    op.add_column("fundamental_snapshots", sa.Column("enterprise_to_ebitda", sa.Float()))
    op.add_column("fundamental_snapshots", sa.Column("total_debt", sa.Float()))
    op.add_column("fundamental_snapshots", sa.Column("total_cash", sa.Float()))
    op.add_column("fundamental_snapshots", sa.Column("ebitda", sa.Float()))
    op.add_column("fundamental_snapshots", sa.Column("total_revenue", sa.Float()))
    op.add_column("fundamental_snapshots", sa.Column("free_cash_flow", sa.Float()))
    op.add_column("fundamental_snapshots", sa.Column("free_cash_flow_margin", sa.Float()))
    op.add_column("fundamental_snapshots", sa.Column("current_ratio", sa.Float()))
    op.add_column("fundamental_snapshots", sa.Column("interest_coverage", sa.Float()))
    op.add_column("fundamental_snapshots", sa.Column("return_on_invested_capital", sa.Float()))

    op.add_column("score_snapshots", sa.Column("fundamental_score_v2", sa.Float()))
    op.add_column("score_snapshots", sa.Column("fundamental_components_v2", sa.JSON()))
    op.add_column("score_snapshots", sa.Column("data_quality_flag", sa.String(length=32)))
    op.add_column("score_snapshots", sa.Column("data_quality_penalty", sa.Float()))


def downgrade() -> None:
    op.drop_column("score_snapshots", "data_quality_penalty")
    op.drop_column("score_snapshots", "data_quality_flag")
    op.drop_column("score_snapshots", "fundamental_components_v2")
    op.drop_column("score_snapshots", "fundamental_score_v2")

    op.drop_column("fundamental_snapshots", "return_on_invested_capital")
    op.drop_column("fundamental_snapshots", "interest_coverage")
    op.drop_column("fundamental_snapshots", "current_ratio")
    op.drop_column("fundamental_snapshots", "free_cash_flow_margin")
    op.drop_column("fundamental_snapshots", "free_cash_flow")
    op.drop_column("fundamental_snapshots", "total_revenue")
    op.drop_column("fundamental_snapshots", "ebitda")
    op.drop_column("fundamental_snapshots", "total_cash")
    op.drop_column("fundamental_snapshots", "total_debt")
    op.drop_column("fundamental_snapshots", "enterprise_to_ebitda")
    op.drop_column("fundamental_snapshots", "enterprise_value")
    op.drop_column("fundamental_snapshots", "net_margin")
    op.drop_column("fundamental_snapshots", "gross_margin")
    op.drop_column("fundamental_snapshots", "fcf_cagr_5y")
    op.drop_column("fundamental_snapshots", "fcf_cagr_3y")
    op.drop_column("fundamental_snapshots", "eps_cagr_5y")
    op.drop_column("fundamental_snapshots", "eps_cagr_3y")
    op.drop_column("fundamental_snapshots", "revenue_cagr_5y")
    op.drop_column("fundamental_snapshots", "revenue_cagr_3y")
