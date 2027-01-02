"""add service products with duration_minutes

Revision ID: b7e2c91a4d10
Revises: 4825248fccd9
Create Date: 2027-01-01 14:10:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b7e2c91a4d10"
down_revision: str | None = "4825248fccd9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("products", sa.Column("duration_minutes", sa.Integer(), nullable=True))
    op.drop_constraint("unit_type_columns", "products", type_="check")
    op.create_check_constraint(
        "unit_type_columns",
        "products",
        "(unit_type = 'UNIT_BASED' AND selling_price IS NOT NULL "
        "AND stock_on_hand_units IS NOT NULL AND stock_on_hand_units >= 0 "
        "AND price_per_gram IS NULL AND stock_on_hand_grams IS NULL "
        "AND duration_minutes IS NULL) OR "
        "(unit_type = 'WEIGHT_BASED' AND price_per_gram IS NOT NULL "
        "AND stock_on_hand_grams IS NOT NULL AND stock_on_hand_grams >= 0 "
        "AND selling_price IS NULL AND stock_on_hand_units IS NULL "
        "AND duration_minutes IS NULL) OR "
        "(unit_type = 'SERVICE' AND selling_price IS NOT NULL "
        "AND duration_minutes IS NOT NULL AND duration_minutes > 0 "
        "AND price_per_gram IS NULL AND stock_on_hand_units IS NULL "
        "AND stock_on_hand_grams IS NULL)",
    )
    op.create_check_constraint(
        "duration_minutes_positive",
        "products",
        "duration_minutes IS NULL OR duration_minutes > 0",
    )


def downgrade() -> None:
    op.drop_constraint("duration_minutes_positive", "products", type_="check")
    op.drop_constraint("unit_type_columns", "products", type_="check")
    op.create_check_constraint(
        "unit_type_columns",
        "products",
        "(unit_type = 'UNIT_BASED' AND selling_price IS NOT NULL "
        "AND stock_on_hand_units IS NOT NULL AND stock_on_hand_units >= 0 "
        "AND price_per_gram IS NULL AND stock_on_hand_grams IS NULL) OR "
        "(unit_type = 'WEIGHT_BASED' AND price_per_gram IS NOT NULL "
        "AND stock_on_hand_grams IS NOT NULL AND stock_on_hand_grams >= 0 "
        "AND selling_price IS NULL AND stock_on_hand_units IS NULL)",
    )
    op.drop_column("products", "duration_minutes")
