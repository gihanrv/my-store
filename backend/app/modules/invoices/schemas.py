"""Invoice API schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class InvoiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    invoice_number: str
    sale_id: uuid.UUID
    customer_id: uuid.UUID
    status: str
    total_snapshot: Decimal
    currency_code: str
    issued_at: datetime | None
    pdf_available: bool
    email_status: str | None = None
    created_at: datetime


class InvoiceDownloadResponse(BaseModel):
    invoice_id: uuid.UUID
    invoice_number: str
    download_url: str
    expires_in_seconds: int


class InvoiceResendResponse(BaseModel):
    invoice_id: uuid.UUID
    status: str
    notification_status: str
    provider_message_id: str | None = None
