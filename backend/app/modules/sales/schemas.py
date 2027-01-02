"""Sales and bracelet API schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class BraceletComponentInput(BaseModel):
    product_id: uuid.UUID
    quantity_units: int | None = Field(default=None, gt=0)
    quantity_grams: Decimal | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def one_qty(self) -> BraceletComponentInput:
        if (self.quantity_units is None) == (self.quantity_grams is None):
            raise ValueError("Provide exactly one of quantity_units or quantity_grams")
        return self


class DiscountInput(BaseModel):
    type: str = Field(pattern="^(amount|percent)$")
    value: Decimal = Field(ge=0)
    authorization_code: str = Field(min_length=4)


class BraceletQuoteRequest(BaseModel):
    customer_id: uuid.UUID
    components: list[BraceletComponentInput] = Field(min_length=1)
    assembly_product_id: uuid.UUID | None = None
    discount: DiscountInput | None = None


class PricedLineResponse(BaseModel):
    product_id: uuid.UUID
    sku: str
    name: str
    quantity_units: int | None
    quantity_grams: Decimal | None
    unit_price: Decimal
    line_total: Decimal
    is_assembly_charge: bool = False


class BraceletQuoteResponse(BaseModel):
    customer_id: uuid.UUID
    currency_code: str = "LKR"
    lines: list[PricedLineResponse]
    subtotal: Decimal
    discount_total: Decimal
    tax_total: Decimal
    total: Decimal


class PaymentInput(BaseModel):
    method: str = Field(pattern="^(CASH|CARD_TERMINAL|BANK_TRANSFER|OTHER)$")
    amount: Decimal = Field(gt=0)
    external_reference: str | None = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def card_needs_reference(self) -> PaymentInput:
        if self.method == "CARD_TERMINAL" and not self.external_reference:
            raise ValueError("CARD_TERMINAL payments require external_reference")
        return self


class BraceletFinalizeRequest(BaseModel):
    customer_id: uuid.UUID
    components: list[BraceletComponentInput] = Field(min_length=1)
    assembly_product_id: uuid.UUID | None = None
    discount: DiscountInput | None = None
    payments: list[PaymentInput] = Field(min_length=1)


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    method: str
    amount: Decimal
    currency_code: str
    external_reference: str | None
    paid_at: datetime
    reconciliation_status: str


class SaleItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_id: uuid.UUID | None
    sku: str
    name: str
    quantity_units: int | None
    quantity_grams: Decimal | None
    unit_price: Decimal
    line_discount: Decimal
    line_tax: Decimal
    line_total: Decimal


class SaleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sale_number: str | None
    customer_id: uuid.UUID
    status: str
    sale_type: str
    subtotal: Decimal
    discount_total: Decimal
    tax_total: Decimal
    total: Decimal
    currency_code: str
    idempotency_key: str | None
    completed_at: datetime | None
    created_at: datetime
    items: list[SaleItemResponse] = []
    payments: list[PaymentResponse] = []
    invoice_id: uuid.UUID | None = None
    invoice_number: str | None = None


class RefundCreateRequest(BaseModel):
    amount: Decimal = Field(gt=0)
    reason: str = Field(min_length=1, max_length=500)
    authorization_code: str = Field(min_length=4)


class StandardSaleLineInput(BaseModel):
    """Catalog line for mixed product/service sales on one invoice."""

    product_id: uuid.UUID
    quantity_units: int | None = Field(default=None, gt=0)
    quantity_grams: Decimal | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def one_qty(self) -> StandardSaleLineInput:
        if (self.quantity_units is None) == (self.quantity_grams is None):
            raise ValueError("Provide exactly one of quantity_units or quantity_grams")
        return self


class StandardSaleQuoteRequest(BaseModel):
    customer_id: uuid.UUID
    lines: list[StandardSaleLineInput] = Field(min_length=1)
    discount: DiscountInput | None = None


class StandardSaleFinalizeRequest(BaseModel):
    customer_id: uuid.UUID
    lines: list[StandardSaleLineInput] = Field(min_length=1)
    discount: DiscountInput | None = None
    payments: list[PaymentInput] = Field(min_length=1)
