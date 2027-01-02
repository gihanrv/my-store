"""Invoice job queue adapters (sync today; SQS later)."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import AppError


class InvoiceQueue:
    def enqueue_generate(self, invoice_id: uuid.UUID, *, session: Session) -> None:
        raise NotImplementedError


class SyncInvoiceQueue(InvoiceQueue):
    """Processes invoice generation inline using the caller's DB session."""

    def enqueue_generate(self, invoice_id: uuid.UUID, *, session: Session) -> None:
        from app.modules.invoices.worker import process_invoice

        process_invoice(session, invoice_id)


class SqsInvoiceQueue(InvoiceQueue):
    def enqueue_generate(self, invoice_id: uuid.UUID, *, session: Session) -> None:
        _ = session
        raise AppError(
            status_code=501,
            title="Not Implemented",
            detail="SQS invoice queue is not configured in this environment",
        )


def get_invoice_queue(settings: Settings | None = None) -> InvoiceQueue:
    cfg = settings or get_settings()
    if cfg.queue_mode == "sync":
        return SyncInvoiceQueue()
    return SqsInvoiceQueue()
