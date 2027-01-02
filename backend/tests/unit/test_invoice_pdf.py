"""Unit tests for invoice PDF rendering."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from app.modules.invoices.pdf import (
    InvoiceLineView,
    InvoicePaymentView,
    InvoicePdfData,
    render_invoice_pdf,
)


def test_render_invoice_pdf_contains_pdf_header() -> None:
    pdf = render_invoice_pdf(
        InvoicePdfData(
            invoice_number="CSHA-2027-000001",
            issued_at=datetime(2027, 1, 1, 10, 30, tzinfo=UTC),
            business_legal_name="Cerridwen Spiritual Healing Academy",
            business_address="112 Bernard Soysa Mawatha, Colombo 00500",
            business_phone="076 728 0424",
            business_phone_alt="+94 112 368 805",
            business_email="cerridwenhealing@gmail.com",
            customer_name="Asha Perera",
            customer_email="asha@example.com",
            customer_phone="0771234567",
            currency_code="LKR",
            lines=[
                InvoiceLineView(
                    name="Reiki Healing 30min",
                    sku="SRV-REIKI",
                    quantity_label="1",
                    unit_price=Decimal("3500.00"),
                    line_total=Decimal("3500.00"),
                )
            ],
            subtotal=Decimal("3500.00"),
            discount_total=Decimal("0.00"),
            total=Decimal("3500.00"),
            payments=[
                InvoicePaymentView(method="CASH", amount=Decimal("3500.00"), external_reference=None)
            ],
        )
    )
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 500
