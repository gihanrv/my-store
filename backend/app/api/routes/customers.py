"""Customer API routes."""

from __future__ import annotations

import csv
import io
import uuid

from fastapi import APIRouter, Query
from fastapi.responses import PlainTextResponse

from app.api.deps import CurrentPrincipal, DbSession
from app.modules.customers.schemas import (
    CustomerCreate,
    CustomerPurchaseItem,
    CustomerResponse,
    CustomerSelfUpdate,
    CustomerUpdate,
    GoogleSheetsImportStub,
    ImportCreateRequest,
    ImportJobResponse,
    ImportPreviewResponse,
)
from app.modules.customers.service import CustomerService
from app.schemas.common import Page

router = APIRouter(prefix="/v1/customers", tags=["customers"])


@router.post("", response_model=CustomerResponse)
def create_customer(
    body: CustomerCreate, principal: CurrentPrincipal, session: DbSession
) -> CustomerResponse:
    customer = CustomerService(session).create(principal, body)
    return CustomerResponse.model_validate(customer)


@router.get("", response_model=Page[CustomerResponse])
def list_customers(
    principal: CurrentPrincipal,
    session: DbSession,
    q: str | None = None,
    status: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
) -> Page[CustomerResponse]:
    rows, total = CustomerService(session).search(
        principal, q=q, status=status, page=page, page_size=page_size
    )
    return Page(
        data=[CustomerResponse.model_validate(r) for r in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/export")
def export_customers(
    principal: CurrentPrincipal,
    session: DbSession,
    status: str | None = None,
) -> PlainTextResponse:
    rows = CustomerService(session).export_rows(principal, status=status)
    buffer = io.StringIO()
    writer = csv.DictWriter(
        buffer,
        fieldnames=[
            "customer_number",
            "full_name",
            "email",
            "phone",
            "city",
            "country",
            "status",
        ],
    )
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {
                "customer_number": row.customer_number,
                "full_name": row.full_name,
                "email": row.email or "",
                "phone": row.phone or "",
                "city": row.city or "",
                "country": row.country or "",
                "status": row.status,
            }
        )
    return PlainTextResponse(buffer.getvalue(), media_type="text/csv")


@router.post("/imports", response_model=ImportJobResponse)
def create_import(
    body: ImportCreateRequest, principal: CurrentPrincipal, session: DbSession
) -> ImportJobResponse:
    job = CustomerService(session).create_import_job(
        principal,
        source_filename=body.source_filename,
        csv_text=body.csv_text,
        column_mapping=body.column_mapping,
    )
    return ImportJobResponse(
        id=job.id,
        status=job.status,
        source_filename=job.source_filename,
        column_mapping=job.column_mapping,
        preview_stats=job.preview_stats,
        error_report=job.error_report,
    )


@router.post("/imports/google-sheets", response_model=GoogleSheetsImportStub)
def google_sheets_stub(body: GoogleSheetsImportStub, principal: CurrentPrincipal) -> GoogleSheetsImportStub:
    principal.require_permission("customers:import")
    return body


@router.post("/imports/{job_id}/preview", response_model=ImportPreviewResponse)
def preview_import(
    job_id: uuid.UUID, principal: CurrentPrincipal, session: DbSession
) -> ImportPreviewResponse:
    job = CustomerService(session).preview_import(principal, job_id)
    stats = dict(job.preview_stats or {})
    rows = stats.pop("preview_rows", [])
    return ImportPreviewResponse(job_id=job.id, status=job.status, preview_stats=stats, rows=rows)


@router.post("/imports/{job_id}/commit", response_model=ImportJobResponse)
def commit_import(
    job_id: uuid.UUID, principal: CurrentPrincipal, session: DbSession
) -> ImportJobResponse:
    job = CustomerService(session).commit_import(principal, job_id)
    return ImportJobResponse(
        id=job.id,
        status=job.status,
        source_filename=job.source_filename,
        column_mapping=job.column_mapping,
        preview_stats=job.preview_stats,
        error_report=job.error_report,
    )


@router.get("/{customer_id}", response_model=CustomerResponse)
def get_customer(
    customer_id: uuid.UUID, principal: CurrentPrincipal, session: DbSession
) -> CustomerResponse:
    customer = CustomerService(session).get(principal, customer_id)
    return CustomerResponse.model_validate(customer)


@router.patch("/{customer_id}", response_model=CustomerResponse)
def update_customer(
    customer_id: uuid.UUID,
    body: CustomerUpdate,
    principal: CurrentPrincipal,
    session: DbSession,
) -> CustomerResponse:
    if principal.is_customer_only():
        payload: CustomerUpdate | CustomerSelfUpdate = CustomerSelfUpdate.model_validate(
            body.model_dump(
                exclude_unset=True,
                include={
                    "phone",
                    "address_line1",
                    "address_line2",
                    "city",
                    "region",
                    "postal_code",
                    "country",
                    "marketing_opt_in",
                },
            )
        )
    else:
        payload = body
    customer = CustomerService(session).update(principal, customer_id, payload)
    return CustomerResponse.model_validate(customer)


@router.get("/{customer_id}/purchases", response_model=list[CustomerPurchaseItem])
def customer_purchases(
    customer_id: uuid.UUID, principal: CurrentPrincipal, session: DbSession
) -> list[CustomerPurchaseItem]:
    sales = CustomerService(session).purchases(principal, customer_id)
    return [
        CustomerPurchaseItem(
            sale_id=sale.id,
            sale_number=sale.sale_number,
            status=sale.status,
            total=str(sale.total),
            currency_code=sale.currency_code,
            completed_at=sale.completed_at,
        )
        for sale in sales
    ]
