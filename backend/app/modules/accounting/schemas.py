"""Expense and reconciliation schemas."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ExpenseCreate(BaseModel):
    amount: Decimal = Field(gt=0)
    category: str = Field(min_length=1, max_length=120)
    incurred_on: date
    notes: str | None = Field(default=None, max_length=1000)


class ExpenseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    amount: Decimal
    currency_code: str
    category: str
    incurred_on: date
    notes: str | None
    recorded_by: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class PaymentReconcileRequest(BaseModel):
    payment_ids: list[uuid.UUID] = Field(min_length=1)
    status: str = Field(pattern="^(RECONCILED|DISPUTED)$")


class PaymentReconcileResult(BaseModel):
    updated: int
    status: str
    payment_ids: list[uuid.UUID]
