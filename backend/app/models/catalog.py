"""Categories, suppliers, and products."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import CatalogStatus
from app.models.base import MONEY, WEIGHT, Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.inventory import InventoryMovement
    from app.models.sales import BraceletComponent, SaleItem


class Category(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "categories"

    name: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=CatalogStatus.ACTIVE.value
    )

    products: Mapped[list[Product]] = relationship("Product", back_populates="category")


class Supplier(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "suppliers"

    name: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    contact_email: Mapped[str | None] = mapped_column(Text)
    contact_phone: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=CatalogStatus.ACTIVE.value
    )

    products: Mapped[list[Product]] = relationship("Product", back_populates="supplier")


class Product(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint(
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
            name="unit_type_columns",
        ),
        CheckConstraint("purchase_cost >= 0", name="purchase_cost_nonneg"),
        CheckConstraint(
            "selling_price IS NULL OR selling_price >= 0", name="selling_price_nonneg"
        ),
        CheckConstraint(
            "price_per_gram IS NULL OR price_per_gram >= 0", name="price_per_gram_nonneg"
        ),
        CheckConstraint(
            "min_stock_units IS NULL OR min_stock_units >= 0", name="min_stock_units_nonneg"
        ),
        CheckConstraint(
            "min_stock_grams IS NULL OR min_stock_grams >= 0", name="min_stock_grams_nonneg"
        ),
        CheckConstraint(
            "duration_minutes IS NULL OR duration_minutes > 0",
            name="duration_minutes_positive",
        ),
    )

    sku: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    category_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    supplier_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("suppliers.id", ondelete="SET NULL"), index=True
    )
    unit_type: Mapped[str] = mapped_column(String(32), nullable=False)
    purchase_cost: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    selling_price: Mapped[Decimal | None] = mapped_column(MONEY)
    price_per_gram: Mapped[Decimal | None] = mapped_column(MONEY)
    stock_on_hand_units: Mapped[int | None] = mapped_column(Integer)
    stock_on_hand_grams: Mapped[Decimal | None] = mapped_column(WEIGHT)
    min_stock_units: Mapped[int | None] = mapped_column(Integer)
    min_stock_grams: Mapped[Decimal | None] = mapped_column(WEIGHT)
    duration_minutes: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=CatalogStatus.ACTIVE.value, index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    category: Mapped[Category] = relationship("Category", back_populates="products")
    supplier: Mapped[Supplier | None] = relationship("Supplier", back_populates="products")
    movements: Mapped[list[InventoryMovement]] = relationship(
        "InventoryMovement", back_populates="product"
    )
    sale_items: Mapped[list[SaleItem]] = relationship("SaleItem", back_populates="product")
    bracelet_components: Mapped[list[BraceletComponent]] = relationship(
        "BraceletComponent", back_populates="product"
    )
