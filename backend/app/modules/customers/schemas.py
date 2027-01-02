"""Customer API schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.modules.customers.email_norm import normalize_email


class CustomerCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    region: str | None = None
    postal_code: str | None = None
    country: str | None = None
    marketing_opt_in: bool = False

    @field_validator("email", mode="before")
    @classmethod
    def _norm_email(cls, value: object) -> object:
        if isinstance(value, str):
            return normalize_email(value)
        return value

    @field_validator("full_name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("full_name is required")
        return cleaned


class CustomerUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    region: str | None = None
    postal_code: str | None = None
    country: str | None = None
    marketing_opt_in: bool | None = None
    status: str | None = Field(default=None, pattern="^(ACTIVE|INACTIVE|ARCHIVED)$")

    @field_validator("email", mode="before")
    @classmethod
    def _norm_email(cls, value: object) -> object:
        if isinstance(value, str):
            return normalize_email(value)
        return value


class CustomerSelfUpdate(BaseModel):
    """Limited fields a CUSTOMER may change on their own profile."""

    phone: str | None = Field(default=None, max_length=40)
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    region: str | None = None
    postal_code: str | None = None
    country: str | None = None
    marketing_opt_in: bool | None = None


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_number: str
    full_name: str
    email: str | None
    phone: str | None
    address_line1: str | None
    address_line2: str | None
    city: str | None
    region: str | None
    postal_code: str | None
    country: str | None
    status: str
    marketing_opt_in: bool
    user_id: uuid.UUID | None
    registered_at: datetime
    created_at: datetime
    updated_at: datetime


class CustomerPurchaseItem(BaseModel):
    sale_id: uuid.UUID
    sale_number: str | None
    status: str
    total: str
    currency_code: str
    completed_at: datetime | None


class ImportCreateRequest(BaseModel):
    """CSV import job creation. Google Sheets sync is intentionally out of MVP scope."""

    source_filename: str = Field(min_length=1, max_length=255)
    csv_text: str = Field(min_length=1)
    column_mapping: dict[str, str] | None = None


class ImportJobResponse(BaseModel):
    id: uuid.UUID
    status: str
    source_filename: str
    column_mapping: dict[str, Any] | None
    preview_stats: dict[str, Any] | None
    error_report: dict[str, Any] | None


class ImportPreviewResponse(BaseModel):
    job_id: uuid.UUID
    status: str
    preview_stats: dict[str, Any]
    rows: list[dict[str, Any]]


class GoogleSheetsImportStub(BaseModel):
    """Interface stub only — not implemented for MVP."""

    spreadsheet_id: str
    range_a1: str = "Sheet1!A:Z"
    note: str = "Google Sheets integration is deferred; use CSV import for MVP."
