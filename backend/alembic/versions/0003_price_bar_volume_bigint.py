"""Use bigint for price bar volume.

Revision ID: 0003_price_bar_volume_bigint
Revises: 0002_signal_outcomes
Create Date: 2026-04-21
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_price_bar_volume_bigint"
down_revision: str | None = "0002_signal_outcomes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("price_bars_daily", "volume", existing_type=sa.Integer(), type_=sa.BigInteger())
    op.alter_column("price_bars_weekly", "volume", existing_type=sa.Integer(), type_=sa.BigInteger())


def downgrade() -> None:
    op.alter_column("price_bars_weekly", "volume", existing_type=sa.BigInteger(), type_=sa.Integer())
    op.alter_column("price_bars_daily", "volume", existing_type=sa.BigInteger(), type_=sa.Integer())
