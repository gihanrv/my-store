"""Immutable inventory movement ledger."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import MONEY, WEIGHT, Base, CreatedAtMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.catalog import Product
    from app.models.user import User


class InventoryMovement(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Stock ledger row.

    Quantity convention: **signed**. Positive increases on-hand stock;
    negative decreases it. ``movement_type`` classifies the business reason.
    Rows are immutable — corrections use REVERSAL rows.
    """

    __tablename__ = "inventory_movements"
    __table_args__ = (
        CheckConstraint(
            "(quantity_units IS NOT NULL AND quantity_grams IS NULL) OR "
            "(quantity_units IS NULL AND quantity_grams IS NOT NULL)",
            name="one_quantity_domain",
        ),
        CheckConstraint(
            "quantity_units IS NULL OR quantity_units <> 0", name="units_nonzero"
        ),
        CheckConstraint(
            "quantity_grams IS NULL OR quantity_grams <> 0", name="grams_nonzero"
        ),
    )

    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    movement_type: Mapped[str] = mapped_column(String(32), nullable=False)
    quantity_units: Mapped[int | None] = mapped_column(Integer)
    quantity_grams: Mapped[Decimal | None] = mapped_column(WEIGHT)
    unit_cost_snapshot: Mapped[Decimal | None] = mapped_column(MONEY)
    reference_type: Mapped[str | None] = mapped_column(Text)
    reference_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    reason: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )

    product: Mapped[Product] = relationship("Product", back_populates="movements")
    creator: Mapped[User | None] = relationship("User")
