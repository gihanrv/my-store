"""Financial report response schemas."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field

REPORT_DISCLAIMER = (
    "Operational / management reports — not audited financial statements."
)


class MethodTotal(BaseModel):
    method: str
    amount: Decimal
    count: int


class CategoryTotal(BaseModel):
    category: str
    amount: Decimal
    count: int


class FinancialReportResponse(BaseModel):
    period_type: str
    label: str
    timezone: str
    local_start_date: date
    local_end_date: date
    currency_code: str = "LKR"
    sales_count: int
    sales_gross: Decimal
    discount_total: Decimal
    payments_total: Decimal
    payments_by_method: list[MethodTotal]
    unreconciled_payments_count: int
    unreconciled_payments_amount: Decimal
    refunds_total: Decimal
    expenses_total: Decimal
    expenses_by_category: list[CategoryTotal]
    net_operational: Decimal = Field(
        description="sales_gross - refunds_total - expenses_total"
    )
    disclaimer: str = REPORT_DISCLAIMER
