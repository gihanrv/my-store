"""Sales, line items, bracelet components, payments, and refunds."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import (
    PaymentMethod,
    ReconciliationStatus,
    RefundStatus,
    SaleStatus,
    SaleType,
)
from app.models.base import MONEY, WEIGHT, Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.catalog import Product
    from app.models.customer import Customer
    from app.models.invoice import Invoice
    from app.models.user import User


class Sale(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "sales"
    __table_args__ = (
        CheckConstraint("subtotal >= 0", name="subtotal_nonneg"),
        CheckConstraint("discount_total >= 0", name="discount_nonneg"),
        CheckConstraint("tax_total >= 0", name="tax_nonneg"),
        CheckConstraint("total >= 0", name="total_nonneg"),
        CheckConstraint("currency_code = 'LKR'", name="currency_lkr"),
    )

    sale_number: Mapped[str | None] = mapped_column(Text, unique=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("customers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=SaleStatus.DRAFT.value, index=True
    )
    sale_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default=SaleType.STANDARD.value
    )
    subtotal: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=Decimal("0.00"))
    discount_total: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=Decimal("0.00"))
    tax_total: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=Decimal("0.00"))
    total: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=Decimal("0.00"))
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False, default="LKR")
    idempotency_key: Mapped[str | None] = mapped_column(Text, unique=True)
    discount_authorization_code_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("authorization_codes.id", ondelete="RESTRICT")
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)

    customer: Mapped[Customer] = relationship("Customer", back_populates="sales")
    items: Mapped[list[SaleItem]] = relationship("SaleItem", back_populates="sale")
    bracelet_components: Mapped[list[BraceletComponent]] = relationship(
        "BraceletComponent", back_populates="sale"
    )
    payments: Mapped[list[Payment]] = relationship("Payment", back_populates="sale")
    refunds: Mapped[list[Refund]] = relationship("Refund", back_populates="sale")
    invoice: Mapped[Invoice | None] = relationship("Invoice", back_populates="sale", uselist=False)
    creator: Mapped[User | None] = relationship("User", foreign_keys=[created_by])


class SaleItem(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "sale_items"
    __table_args__ = (
        CheckConstraint(
            "(quantity_units IS NOT NULL AND quantity_grams IS NULL) OR "
            "(quantity_units IS NULL AND quantity_grams IS NOT NULL)",
            name="sale_item_one_qty",
        ),
        CheckConstraint("unit_price >= 0", name="sale_item_unit_price_nonneg"),
        CheckConstraint("line_discount >= 0", name="sale_item_discount_nonneg"),
        CheckConstraint("line_tax >= 0", name="sale_item_tax_nonneg"),
        CheckConstraint("line_total >= 0", name="sale_item_total_nonneg"),
    )

    sale_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sales.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    product_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="RESTRICT"), index=True
    )
    sku: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    quantity_units: Mapped[int | None] = mapped_column(Integer)
    quantity_grams: Mapped[Decimal | None] = mapped_column(WEIGHT)
    unit_price: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    line_discount: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=Decimal("0.00"))
    line_tax: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=Decimal("0.00"))
    line_total: Mapped[Decimal] = mapped_column(MONEY, nullable=False)

    sale: Mapped[Sale] = relationship("Sale", back_populates="items")
    product: Mapped[Product | None] = relationship("Product", back_populates="sale_items")


class BraceletComponent(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "bracelet_components"
    __table_args__ = (
        CheckConstraint(
            "(is_assembly_charge = true) OR "
            "((quantity_units IS NOT NULL AND quantity_grams IS NULL) OR "
            "(quantity_units IS NULL AND quantity_grams IS NOT NULL))",
            name="bracelet_qty_or_assembly",
        ),
        CheckConstraint("unit_price_snapshot >= 0", name="bracelet_price_nonneg"),
        CheckConstraint("line_total_snapshot >= 0", name="bracelet_line_nonneg"),
    )

    sale_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sales.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity_units: Mapped[int | None] = mapped_column(Integer)
    quantity_grams: Mapped[Decimal | None] = mapped_column(WEIGHT)
    unit_price_snapshot: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    line_total_snapshot: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    is_assembly_charge: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    sale: Mapped[Sale] = relationship("Sale", back_populates="bracelet_components")
    product: Mapped[Product] = relationship("Product", back_populates="bracelet_components")


class Payment(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Immutable payment record. No raw card data — terminal reference only."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="payment_amount_positive"),
        CheckConstraint("currency_code = 'LKR'", name="payment_currency_lkr"),
    )

    sale_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sales.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    method: Mapped[str] = mapped_column(
        String(32), nullable=False, default=PaymentMethod.CASH.value
    )
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False, default="LKR")
    external_reference: Mapped[str | None] = mapped_column(Text)
    paid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    reconciliation_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=ReconciliationStatus.UNRECONCILED.value,
        index=True,
    )
    recorded_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )

    sale: Mapped[Sale] = relationship("Sale", back_populates="payments")
    recorder: Mapped[User | None] = relationship("User")


class Refund(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "refunds"
    __table_args__ = (CheckConstraint("amount > 0", name="refund_amount_positive"),)

    sale_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sales.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=RefundStatus.PENDING.value
    )
    authorization_code_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("authorization_codes.id", ondelete="RESTRICT"), nullable=False
    )
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )

    sale: Mapped[Sale] = relationship("Sale", back_populates="refunds")
