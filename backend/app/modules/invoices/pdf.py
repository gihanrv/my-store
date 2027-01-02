"""Render tax-inclusive LKR invoice PDFs for Cerridwen Spiritual Healing Academy."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


@dataclass(frozen=True)
class InvoiceLineView:
    name: str
    sku: str
    quantity_label: str
    unit_price: Decimal
    line_total: Decimal


@dataclass(frozen=True)
class InvoicePaymentView:
    method: str
    amount: Decimal
    external_reference: str | None


@dataclass(frozen=True)
class InvoicePdfData:
    invoice_number: str
    issued_at: datetime
    business_legal_name: str
    business_address: str
    business_phone: str
    business_phone_alt: str
    business_email: str
    customer_name: str
    customer_email: str | None
    customer_phone: str | None
    currency_code: str
    lines: list[InvoiceLineView]
    subtotal: Decimal
    discount_total: Decimal
    total: Decimal
    payments: list[InvoicePaymentView]


def _money(value: Decimal) -> str:
    return f"{value:.2f}"


def render_invoice_pdf(data: InvoicePdfData) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Invoice {data.invoice_number}",
    )
    styles = getSampleStyleSheet()
    brand = ParagraphStyle(
        "Brand",
        parent=styles["Heading1"],
        fontSize=16,
        spaceAfter=4,
        textColor=colors.HexColor("#1f3b2c"),
    )
    muted = ParagraphStyle(
        "Muted",
        parent=styles["Normal"],
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#445044"),
    )
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=10, leading=13)
    note = ParagraphStyle(
        "Note",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#333333"),
        spaceBefore=10,
    )

    story: list[Flowable] = [
        Paragraph(data.business_legal_name, brand),
        Paragraph(data.business_address, muted),
        Paragraph(
            f"Phone: {data.business_phone} / {data.business_phone_alt}<br/>Email: {data.business_email}",
            muted,
        ),
        Spacer(1, 8),
        Paragraph(f"<b>Invoice</b> {data.invoice_number}", body),
        Paragraph(
            f"Issued: {data.issued_at.strftime('%Y-%m-%d %H:%M %Z') or data.issued_at.isoformat()}",
            body,
        ),
        Spacer(1, 8),
        Paragraph(f"<b>Bill to</b><br/>{data.customer_name}", body),
    ]
    if data.customer_email:
        story.append(Paragraph(f"Email: {data.customer_email}", muted))
    if data.customer_phone:
        story.append(Paragraph(f"Phone: {data.customer_phone}", muted))
    story.append(Spacer(1, 10))

    table_data: list[list[str]] = [["Item", "SKU", "Qty", f"Unit ({data.currency_code})", "Total"]]
    for line in data.lines:
        table_data.append(
            [
                line.name,
                line.sku,
                line.quantity_label,
                _money(line.unit_price),
                _money(line.line_total),
            ]
        )
    table = Table(table_data, colWidths=[70 * mm, 28 * mm, 22 * mm, 28 * mm, 28 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8efe8")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#b7c4b7")),
                ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 8))
    story.append(Paragraph(f"Subtotal: {_money(data.subtotal)} {data.currency_code}", body))
    if data.discount_total > 0:
        story.append(Paragraph(f"Discount: {_money(data.discount_total)} {data.currency_code}", body))
    story.append(Paragraph(f"<b>Total: {_money(data.total)} {data.currency_code}</b>", body))
    story.append(Spacer(1, 6))
    story.append(Paragraph("<b>Payments</b>", body))
    for payment in data.payments:
        ref = f" ({payment.external_reference})" if payment.external_reference else ""
        story.append(
            Paragraph(
                f"{payment.method}{ref}: {_money(payment.amount)} {data.currency_code}",
                muted,
            )
        )
    story.append(
        Paragraph(
            "Prices are tax-inclusive. No separate tax percentage is shown on this invoice.",
            note,
        )
    )
    doc.build(story)
    return buffer.getvalue()
