"""Inventory adjustment and movement schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StockAdjustmentCreate(BaseModel):
    product_id: uuid.UUID
    quantity_units: int | None = None
    quantity_grams: Decimal | None = None
    reason: str = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def one_quantity(self) -> StockAdjustmentCreate:
        has_units = self.quantity_units is not None
        has_grams = self.quantity_grams is not None
        if has_units == has_grams:
            raise ValueError("Provide exactly one of quantity_units or quantity_grams")
        if has_units and self.quantity_units == 0:
            raise ValueError("quantity_units cannot be zero")
        if has_grams and self.quantity_grams == 0:
            raise ValueError("quantity_grams cannot be zero")
        return self


class InventoryMovementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_id: uuid.UUID
    movement_type: str
    quantity_units: int | None
    quantity_grams: Decimal | None
    unit_cost_snapshot: Decimal | None
    reason: str | None
    created_at: datetime
    created_by: uuid.UUID | None


class LowStockItem(BaseModel):
    product_id: uuid.UUID
    sku: str
    name: str
    unit_type: str
    stock_on_hand_units: int | None
    stock_on_hand_grams: Decimal | None
    min_stock_units: int | None
    min_stock_grams: Decimal | None
