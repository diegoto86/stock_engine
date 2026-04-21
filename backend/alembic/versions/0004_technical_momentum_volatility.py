"""Add momentum and volatility technical fields.

Revision ID: 0004_tech_momentum_vol
Revises: 0003_price_bar_volume_bigint
Create Date: 2026-04-21
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_tech_momentum_vol"
down_revision: str | None = "0003_price_bar_volume_bigint"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("technical_snapshots", sa.Column("momentum_1m", sa.Float()))
    op.add_column("technical_snapshots", sa.Column("momentum_3m", sa.Float()))
    op.add_column("technical_snapshots", sa.Column("momentum_6m", sa.Float()))
    op.add_column("technical_snapshots", sa.Column("volatility_20d", sa.Float()))


def downgrade() -> None:
    op.drop_column("technical_snapshots", "volatility_20d")
    op.drop_column("technical_snapshots", "momentum_6m")
    op.drop_column("technical_snapshots", "momentum_3m")
    op.drop_column("technical_snapshots", "momentum_1m")
