"""Invoice generation + delivery pipeline (sync worker / future SQS consumer)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.enums import (
    InvoiceStatus,
    NotificationChannel,
    NotificationPurpose,
    NotificationStatus,
)
from app.core.errors import AppError
from app.integrations.email import EmailMessage, get_email_sender
from app.integrations.storage import get_invoice_storage
from app.models.invoice import Invoice, NotificationEvent
from app.models.sales import Sale
from app.models.settings import BusinessSetting
from app.modules.invoices.pdf import (
    InvoiceLineView,
    InvoicePaymentView,
    InvoicePdfData,
    render_invoice_pdf,
)


def _settings_map(session: Session) -> dict[str, str]:
    rows = session.scalars(select(BusinessSetting)).all()
    return {row.key: row.value for row in rows}


def _quantity_label(*, quantity_units: int | None, quantity_grams: Decimal | None) -> str:
    if quantity_units is not None:
        return str(quantity_units)
    assert quantity_grams is not None
    return f"{quantity_grams} g"


def _load_invoice(session: Session, invoice_id: uuid.UUID) -> Invoice:
    invoice = session.scalars(
        select(Invoice).where(Invoice.id == invoice_id).with_for_update()
    ).first()
    if invoice is None:
        raise AppError(status_code=404, title="Not Found", detail="Invoice not found")

    sale = session.scalars(
        select(Sale)
        .where(Sale.id == invoice.sale_id)
        .options(
            selectinload(Sale.items),
            selectinload(Sale.payments),
            selectinload(Sale.customer),
        )
    ).first()
    if sale is None:
        raise AppError(status_code=404, title="Not Found", detail="Sale for invoice not found")
    invoice.sale = sale

    notifications = list(
        session.scalars(
            select(NotificationEvent).where(NotificationEvent.invoice_id == invoice.id)
        ).all()
    )
    invoice.notifications = notifications
    return invoice


def build_pdf_bytes(session: Session, invoice: Invoice) -> bytes:
    settings = _settings_map(session)
    sale = invoice.sale
    customer = sale.customer
    tz_name = settings.get("timezone", "Asia/Colombo")
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = ZoneInfo("Asia/Colombo")
    issued = invoice.issued_at or datetime.now(UTC)
    if issued.tzinfo is None:
        issued = issued.replace(tzinfo=UTC)
    issued_local = issued.astimezone(tz)

    lines = [
        InvoiceLineView(
            name=item.name,
            sku=item.sku,
            quantity_label=_quantity_label(
                quantity_units=item.quantity_units, quantity_grams=item.quantity_grams
            ),
            unit_price=item.unit_price,
            line_total=item.line_total,
        )
        for item in sale.items
    ]
    payments = [
        InvoicePaymentView(
            method=payment.method,
            amount=payment.amount,
            external_reference=payment.external_reference,
        )
        for payment in sale.payments
    ]
    data = InvoicePdfData(
        invoice_number=invoice.invoice_number,
        issued_at=issued_local,
        business_legal_name=settings.get(
            "business_legal_name", "Cerridwen Spiritual Healing Academy"
        ),
        business_address=settings.get(
            "business_address", "112 Bernard Soysa Mawatha, Colombo 00500"
        ),
        business_phone=settings.get("business_phone", "076 728 0424"),
        business_phone_alt=settings.get("business_phone_alt", "+94 112 368 805"),
        business_email=settings.get("business_email", "cerridwenhealing@gmail.com"),
        customer_name=customer.full_name,
        customer_email=customer.email,
        customer_phone=customer.phone,
        currency_code=invoice.currency_code,
        lines=lines,
        subtotal=sale.subtotal,
        discount_total=sale.discount_total,
        total=invoice.total_snapshot,
        payments=payments,
    )
    return render_invoice_pdf(data)


def process_invoice(session: Session, invoice_id: uuid.UUID) -> Invoice:
    """Idempotent generate + first delivery attempt."""
    invoice = _load_invoice(session, invoice_id)
    if invoice.status == InvoiceStatus.EMAIL_SENT.value and invoice.s3_key:
        return invoice

    if not invoice.s3_key:
        pdf = build_pdf_bytes(session, invoice)
        year = (invoice.issued_at or datetime.now(UTC)).year
        key = f"{year}/{invoice.invoice_number}.pdf"
        stored = get_invoice_storage().put_pdf(key=key, content=pdf)
        invoice.s3_bucket = stored.bucket
        invoice.s3_key = stored.key
        invoice.pdf_sha256 = stored.sha256
        invoice.status = InvoiceStatus.GENERATED.value
        session.flush()

    return deliver_invoice_email(session, invoice)


def deliver_invoice_email(session: Session, invoice: Invoice) -> Invoice:
    """Send or resend invoice email; reuses the single delivery notification row."""
    sale = invoice.sale
    customer = sale.customer
    if not invoice.s3_key or not invoice.s3_bucket:
        raise AppError(status_code=409, title="Conflict", detail="Invoice PDF not generated yet")

    if not customer.email:
        if invoice.status == InvoiceStatus.PENDING_GENERATION.value:
            invoice.status = InvoiceStatus.GENERATED.value
        session.flush()
        return invoice

    notification = next(
        (
            n
            for n in invoice.notifications
            if n.channel == NotificationChannel.EMAIL.value
            and n.purpose == NotificationPurpose.INVOICE_DELIVERY.value
        ),
        None,
    )
    if notification is None:
        notification = NotificationEvent(
            invoice_id=invoice.id,
            channel=NotificationChannel.EMAIL.value,
            purpose=NotificationPurpose.INVOICE_DELIVERY.value,
            status=NotificationStatus.QUEUED.value,
        )
        session.add(notification)
        invoice.notifications.append(notification)
    else:
        notification.status = NotificationStatus.QUEUED.value
        notification.error_detail = None

    invoice.status = InvoiceStatus.EMAIL_QUEUED.value
    session.flush()

    pdf = get_invoice_storage().get_pdf(bucket=invoice.s3_bucket, key=invoice.s3_key)
    _ = get_settings()
    try:
        result = get_email_sender().send(
            EmailMessage(
                to_address=str(customer.email),
                subject=f"Invoice {invoice.invoice_number} — Cerridwen Spiritual Healing Academy",
                body_text=(
                    f"Dear {customer.full_name},\n\n"
                    f"Please find attached invoice {invoice.invoice_number} "
                    f"for {invoice.total_snapshot} {invoice.currency_code}.\n\n"
                    "Prices are tax-inclusive.\n\n"
                    "Cerridwen Spiritual Healing Academy\n"
                ),
                attachment_filename=f"{invoice.invoice_number}.pdf",
                attachment_bytes=pdf,
            )
        )
    except Exception as exc:  # noqa: BLE001 — provider failures must update invoice status
        notification.status = NotificationStatus.FAILED.value
        notification.error_detail = str(exc)[:500]
        invoice.status = InvoiceStatus.EMAIL_FAILED.value
        session.flush()
        return invoice

    notification.status = NotificationStatus.SENT.value
    notification.provider_message_id = result.provider_message_id
    notification.sent_at = datetime.now(UTC)
    notification.error_detail = None
    invoice.status = InvoiceStatus.EMAIL_SENT.value
    session.flush()
    return invoice
