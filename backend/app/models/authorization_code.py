"""Admin-generated single-use authorization codes for discounts and refunds."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import AuthorizationCodePurpose
from app.models.base import MONEY, PERCENT, Base, CreatedAtMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.user import User


class AuthorizationCode(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "authorization_codes"
    __table_args__ = (
        CheckConstraint(
            "max_amount IS NULL OR max_amount >= 0", name="auth_code_max_amount_nonneg"
        ),
        CheckConstraint(
            "max_percent IS NULL OR (max_percent >= 0 AND max_percent <= 100)",
            name="auth_code_max_percent_range",
        ),
    )

    code_hash: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    purpose: Mapped[str] = mapped_column(
        String(32), nullable=False, default=AuthorizationCodePurpose.DISCOUNT.value
    )
    max_amount: Mapped[Decimal | None] = mapped_column(MONEY)
    max_percent: Mapped[Decimal | None] = mapped_column(PERCENT)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    redeemed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    redeemed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    redeemed_for_type: Mapped[str | None] = mapped_column(Text)
    redeemed_for_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))

    creator: Mapped[User] = relationship("User", foreign_keys=[created_by])
    redeemer: Mapped[User | None] = relationship("User", foreign_keys=[redeemed_by])
