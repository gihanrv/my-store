"""Invoice access, download URLs, and email resend."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.enums import (
    InvoiceStatus,
    NotificationChannel,
    NotificationPurpose,
)
from app.core.errors import AppError
from app.integrations.queue import get_invoice_queue
from app.integrations.storage import get_invoice_storage
from app.models.invoice import Invoice
from app.models.sales import Sale
from app.modules.audit.service import AuditService
from app.modules.auth.principal import Principal
from app.modules.invoices.schemas import (
    InvoiceDownloadResponse,
    InvoiceResendResponse,
    InvoiceResponse,
)
from app.modules.invoices.worker import deliver_invoice_email, process_invoice


class InvoiceService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditService(session)

    def enqueue_after_finalize(self, invoice_id: uuid.UUID) -> None:
        get_invoice_queue().enqueue_generate(invoice_id, session=self.session)

    def get(self, principal: Principal, invoice_id: uuid.UUID) -> Invoice:
        invoice = self._load(invoice_id)
        self._authorize_read(principal, invoice)
        return invoice

    def search_mine(
        self, principal: Principal, *, page: int, page_size: int
    ) -> tuple[list[Invoice], int]:
        if principal.customer_id is None:
            raise AppError(status_code=403, title="Forbidden", detail="No customer profile linked")
        return self._search(customer_id=principal.customer_id, page=page, page_size=page_size)

    def download(self, principal: Principal, invoice_id: uuid.UUID) -> InvoiceDownloadResponse:
        invoice = self.get(principal, invoice_id)
        if not invoice.s3_key or not invoice.s3_bucket:
            raise AppError(status_code=409, title="Conflict", detail="Invoice PDF is not ready")
        settings = get_settings()
        url = get_invoice_storage().presign_get(
            bucket=invoice.s3_bucket,
            key=invoice.s3_key,
            ttl_seconds=settings.invoice_presign_ttl_seconds,
        )
        return InvoiceDownloadResponse(
            invoice_id=invoice.id,
            invoice_number=invoice.invoice_number,
            download_url=url,
            expires_in_seconds=settings.invoice_presign_ttl_seconds,
        )

    def read_local_file(self, principal: Principal, key: str, *, expires: int | None) -> bytes:
        """Serve local-mode PDF bytes after authz + expiry check."""
        if expires is not None and expires < int(datetime.now(UTC).timestamp()):
            raise AppError(status_code=403, title="Forbidden", detail="Download link expired")
        invoice = self.session.scalars(select(Invoice).where(Invoice.s3_key == key)).first()
        if invoice is None:
            raise AppError(status_code=404, title="Not Found", detail="Invoice PDF not found")
        self._authorize_read(principal, invoice)
        assert invoice.s3_bucket is not None and invoice.s3_key is not None
        return get_invoice_storage().get_pdf(bucket=invoice.s3_bucket, key=invoice.s3_key)

    def resend_email(self, principal: Principal, invoice_id: uuid.UUID) -> InvoiceResendResponse:
        principal.require_permission("invoices:resend")
        invoice = self._load(invoice_id)
        if not invoice.s3_key:
            process_invoice(self.session, invoice.id)
            invoice = self._load(invoice.id)
        invoice = deliver_invoice_email(self.session, invoice)
        notification = next(
            (
                n
                for n in invoice.notifications
                if n.channel == NotificationChannel.EMAIL.value
                and n.purpose == NotificationPurpose.INVOICE_DELIVERY.value
            ),
            None,
        )
        self.audit.record(
            principal=principal,
            action="invoice.resend_email",
            entity_type="invoice",
            entity_id=invoice.id,
            after={"status": invoice.status},
        )
        return InvoiceResendResponse(
            invoice_id=invoice.id,
            status=invoice.status,
            notification_status=notification.status if notification else "NONE",
            provider_message_id=notification.provider_message_id if notification else None,
        )

    def to_response(self, invoice: Invoice) -> InvoiceResponse:
        email_status = None
        for n in invoice.notifications:
            if (
                n.channel == NotificationChannel.EMAIL.value
                and n.purpose == NotificationPurpose.INVOICE_DELIVERY.value
            ):
                email_status = n.status
                break
        return InvoiceResponse(
            id=invoice.id,
            invoice_number=invoice.invoice_number,
            sale_id=invoice.sale_id,
            customer_id=invoice.sale.customer_id,
            status=invoice.status,
            total_snapshot=invoice.total_snapshot,
            currency_code=invoice.currency_code,
            issued_at=invoice.issued_at,
            pdf_available=bool(invoice.s3_key),
            email_status=email_status,
            created_at=invoice.created_at,
        )

    def _search(
        self, *, customer_id: uuid.UUID, page: int, page_size: int
    ) -> tuple[list[Invoice], int]:
        base = select(Invoice).join(Sale, Sale.id == Invoice.sale_id).where(
            Sale.customer_id == customer_id
        )
        count_stmt = (
            select(func.count())
            .select_from(Invoice)
            .join(Sale, Sale.id == Invoice.sale_id)
            .where(Sale.customer_id == customer_id)
        )
        total = int(self.session.scalar(count_stmt) or 0)
        rows = list(
            self.session.scalars(
                base.options(
                    selectinload(Invoice.sale),
                    selectinload(Invoice.notifications),
                )
                .order_by(Invoice.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return rows, total

    def _load(self, invoice_id: uuid.UUID) -> Invoice:
        invoice = self.session.scalars(
            select(Invoice)
            .where(Invoice.id == invoice_id)
            .options(
                selectinload(Invoice.sale).selectinload(Sale.customer),
                selectinload(Invoice.sale).selectinload(Sale.items),
                selectinload(Invoice.sale).selectinload(Sale.payments),
                selectinload(Invoice.notifications),
            )
        ).first()
        if invoice is None:
            raise AppError(status_code=404, title="Not Found", detail="Invoice not found")
        return invoice

    def _authorize_read(self, principal: Principal, invoice: Invoice) -> None:
        if principal.is_customer_only():
            if principal.customer_id != invoice.sale.customer_id:
                raise AppError(
                    status_code=403, title="Forbidden", detail="Access to this invoice is denied"
                )
            return
        principal.require_permission("invoices:read")

    @staticmethod
    def is_ready(invoice: Invoice) -> bool:
        return invoice.status != InvoiceStatus.PENDING_GENERATION.value and bool(invoice.s3_key)
