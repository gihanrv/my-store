"""Product and category schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    status: str


class ProductCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    category_id: uuid.UUID
    supplier_id: uuid.UUID | None = None
    unit_type: str = Field(pattern="^(UNIT_BASED|WEIGHT_BASED|SERVICE)$")
    purchase_cost: Decimal = Field(ge=0)
    selling_price: Decimal | None = Field(default=None, ge=0)
    price_per_gram: Decimal | None = Field(default=None, ge=0)
    stock_on_hand_units: int | None = Field(default=None, ge=0)
    stock_on_hand_grams: Decimal | None = Field(default=None, ge=0)
    min_stock_units: int | None = Field(default=None, ge=0)
    min_stock_grams: Decimal | None = Field(default=None, ge=0)
    duration_minutes: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_unit_fields(self) -> ProductCreate:
        if self.unit_type == "UNIT_BASED":
            if self.selling_price is None or self.stock_on_hand_units is None:
                raise ValueError("UNIT_BASED products require selling_price and stock_on_hand_units")
            if self.price_per_gram is not None or self.stock_on_hand_grams is not None:
                raise ValueError("UNIT_BASED products cannot set weight fields")
            if self.duration_minutes is not None:
                raise ValueError("UNIT_BASED products cannot set duration_minutes")
        elif self.unit_type == "WEIGHT_BASED":
            if self.price_per_gram is None or self.stock_on_hand_grams is None:
                raise ValueError(
                    "WEIGHT_BASED products require price_per_gram and stock_on_hand_grams"
                )
            if self.selling_price is not None or self.stock_on_hand_units is not None:
                raise ValueError("WEIGHT_BASED products cannot set unit selling/stock fields")
            if self.duration_minutes is not None:
                raise ValueError("WEIGHT_BASED products cannot set duration_minutes")
        else:
            if self.selling_price is None or self.duration_minutes is None:
                raise ValueError("SERVICE offerings require selling_price and duration_minutes")
            if (
                self.price_per_gram is not None
                or self.stock_on_hand_units is not None
                or self.stock_on_hand_grams is not None
            ):
                raise ValueError("SERVICE offerings cannot set inventory/weight fields")
        return self


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    category_id: uuid.UUID | None = None
    supplier_id: uuid.UUID | None = None
    purchase_cost: Decimal | None = Field(default=None, ge=0)
    selling_price: Decimal | None = Field(default=None, ge=0)
    price_per_gram: Decimal | None = Field(default=None, ge=0)
    min_stock_units: int | None = Field(default=None, ge=0)
    min_stock_grams: Decimal | None = Field(default=None, ge=0)
    duration_minutes: int | None = Field(default=None, gt=0)


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sku: str
    name: str
    description: str | None
    category_id: uuid.UUID
    supplier_id: uuid.UUID | None
    unit_type: str
    purchase_cost: Decimal | None = None
    selling_price: Decimal | None
    price_per_gram: Decimal | None
    stock_on_hand_units: int | None
    stock_on_hand_grams: Decimal | None
    min_stock_units: int | None
    min_stock_grams: Decimal | None
    duration_minutes: int | None = None
    status: str
    version: int
    created_at: datetime
    updated_at: datetime
