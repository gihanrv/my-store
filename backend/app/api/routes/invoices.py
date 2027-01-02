"""Invoice read, download, and resend routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Query
from fastapi.responses import Response

from app.api.deps import CurrentPrincipal, DbSession
from app.modules.invoices.schemas import (
    InvoiceDownloadResponse,
    InvoiceResendResponse,
    InvoiceResponse,
)
from app.modules.invoices.service import InvoiceService
from app.schemas.common import Page

router = APIRouter(prefix="/v1", tags=["invoices"])


@router.get("/me/invoices", response_model=Page[InvoiceResponse])
def list_my_invoices(
    principal: CurrentPrincipal,
    session: DbSession,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
) -> Page[InvoiceResponse]:
    service = InvoiceService(session)
    rows, total = service.search_mine(principal, page=page, page_size=page_size)
    return Page(
        data=[service.to_response(row) for row in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/invoices/files/{key:path}")
def download_local_invoice_file(
    key: str,
    principal: CurrentPrincipal,
    session: DbSession,
    expires: int | None = Query(default=None),
) -> Response:
    content = InvoiceService(session).read_local_file(principal, key, expires=expires)
    filename = key.rsplit("/", 1)[-1]
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/invoices/{invoice_id}", response_model=InvoiceResponse)
def get_invoice(
    invoice_id: uuid.UUID, principal: CurrentPrincipal, session: DbSession
) -> InvoiceResponse:
    service = InvoiceService(session)
    invoice = service.get(principal, invoice_id)
    return service.to_response(invoice)


@router.get("/invoices/{invoice_id}/download", response_model=InvoiceDownloadResponse)
def download_invoice(
    invoice_id: uuid.UUID, principal: CurrentPrincipal, session: DbSession
) -> InvoiceDownloadResponse:
    return InvoiceService(session).download(principal, invoice_id)


@router.post("/invoices/{invoice_id}/resend-email", response_model=InvoiceResendResponse)
def resend_invoice_email(
    invoice_id: uuid.UUID, principal: CurrentPrincipal, session: DbSession
) -> InvoiceResendResponse:
    return InvoiceService(session).resend_email(principal, invoice_id)
