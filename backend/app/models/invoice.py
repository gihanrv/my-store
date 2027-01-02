"""Invoices, number sequences, and notification events."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import (
    InvoiceStatus,
    NotificationChannel,
    NotificationPurpose,
    NotificationStatus,
)
from app.models.base import MONEY, Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.sales import Sale


class InvoiceNumberSequence(Base):
    """Year-scoped counter for concurrency-safe invoice numbers (CSHA-YYYY-######)."""

    __tablename__ = "invoice_number_sequences"

    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_value: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class Invoice(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "invoices"
    __table_args__ = (
        CheckConstraint("total_snapshot >= 0", name="invoice_total_nonneg"),
        CheckConstraint("currency_code = 'LKR'", name="invoice_currency_lkr"),
    )

    invoice_number: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    sale_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sales.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=InvoiceStatus.PENDING_GENERATION.value, index=True
    )
    s3_bucket: Mapped[str | None] = mapped_column(Text)
    s3_key: Mapped[str | None] = mapped_column(Text)
    pdf_sha256: Mapped[str | None] = mapped_column(Text)
    issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    total_snapshot: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False, default="LKR")

    sale: Mapped[Sale] = relationship("Sale", back_populates="invoice")
    notifications: Mapped[list[NotificationEvent]] = relationship(
        "NotificationEvent", back_populates="invoice"
    )


class NotificationEvent(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "notification_events"
    __table_args__ = (
        UniqueConstraint(
            "invoice_id",
            "channel",
            "purpose",
            name="uq_notification_events_invoice_channel_purpose",
        ),
    )

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("invoices.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    channel: Mapped[str] = mapped_column(
        String(32), nullable=False, default=NotificationChannel.EMAIL.value
    )
    purpose: Mapped[str] = mapped_column(
        String(64), nullable=False, default=NotificationPurpose.INVOICE_DELIVERY.value
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=NotificationStatus.QUEUED.value
    )
    provider_message_id: Mapped[str | None] = mapped_column(Text)
    error_detail: Mapped[str | None] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    invoice: Mapped[Invoice] = relationship("Invoice", back_populates="notifications")
