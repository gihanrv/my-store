"""Auth API schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class MeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    email: str
    full_name: str
    is_staff: bool
    roles: list[str]
    permissions: list[str]
    customer_id: uuid.UUID | None = None


class AuthorizationCodeCreateRequest(BaseModel):
    purpose: str = Field(pattern="^(DISCOUNT|REFUND)$")
    max_amount: Decimal | None = Field(default=None, ge=0)
    max_percent: Decimal | None = Field(default=None, ge=0, le=100)
    expires_at: datetime
    # Plaintext returned once; never stored.
    # Caller must transmit securely to front desk.


class AuthorizationCodeCreateResponse(BaseModel):
    id: uuid.UUID
    purpose: str
    code: str
    expires_at: datetime
    max_amount: Decimal | None
    max_percent: Decimal | None


class AuthorizationCodeListItem(BaseModel):
    id: uuid.UUID
    purpose: str
    expires_at: datetime
    redeemed_at: datetime | None
    max_amount: Decimal | None
    max_percent: Decimal | None
    created_at: datetime
