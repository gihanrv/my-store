"""Bracelet quote and sales API routes."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import cast

from fastapi import APIRouter, Header, Query

from app.api.deps import CurrentPrincipal, DbSession
from app.core.errors import AppError
from app.models.sales import Sale
from app.modules.sales.pricing import PricedLine
from app.modules.sales.schemas import (
    BraceletFinalizeRequest,
    BraceletQuoteRequest,
    BraceletQuoteResponse,
    PaymentResponse,
    PricedLineResponse,
    RefundCreateRequest,
    SaleItemResponse,
    SaleResponse,
    StandardSaleFinalizeRequest,
    StandardSaleQuoteRequest,
)
from app.modules.sales.service import SalesService
from app.schemas.common import Page

router = APIRouter(prefix="/v1", tags=["sales"])


def _sale_response(sale: Sale) -> SaleResponse:
    invoice = sale.invoice
    return SaleResponse(
        id=sale.id,
        sale_number=sale.sale_number,
        customer_id=sale.customer_id,
        status=sale.status,
        sale_type=sale.sale_type,
        subtotal=sale.subtotal,
        discount_total=sale.discount_total,
        tax_total=sale.tax_total,
        total=sale.total,
        currency_code=sale.currency_code,
        idempotency_key=sale.idempotency_key,
        completed_at=sale.completed_at,
        created_at=sale.created_at,
        items=[SaleItemResponse.model_validate(i) for i in sale.items],
        payments=[PaymentResponse.model_validate(p) for p in sale.payments],
        invoice_id=invoice.id if invoice else None,
        invoice_number=invoice.invoice_number if invoice else None,
    )


@router.post("/bracelets/quotes", response_model=BraceletQuoteResponse)
def quote_bracelet(
    body: BraceletQuoteRequest, principal: CurrentPrincipal, session: DbSession
) -> BraceletQuoteResponse:
    quote = SalesService(session).quote_bracelet(principal, body)
    priced_lines = cast(list[PricedLine], quote["lines"])
    lines = [
        PricedLineResponse(
            product_id=line.product_id,
            sku=line.sku,
            name=line.name,
            quantity_units=line.quantity_units,
            quantity_grams=line.quantity_grams,
            unit_price=line.unit_price,
            line_total=line.line_total,
            is_assembly_charge=line.is_assembly_charge,
        )
        for line in priced_lines
    ]
    return BraceletQuoteResponse(
        customer_id=body.customer_id,
        currency_code="LKR",
        lines=lines,
        subtotal=cast(Decimal, quote["subtotal"]),
        discount_total=cast(Decimal, quote["discount_total"]),
        tax_total=cast(Decimal, quote["tax_total"]),
        total=cast(Decimal, quote["total"]),
    )


@router.post("/sales/bracelets/finalize", response_model=SaleResponse)
def finalize_bracelet_sale(
    body: BraceletFinalizeRequest,
    principal: CurrentPrincipal,
    session: DbSession,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> SaleResponse:
    if not idempotency_key:
        raise AppError(
            status_code=422,
            title="Validation Error",
            detail="Idempotency-Key header is required",
        )
    sale = SalesService(session).finalize_bracelet(
        principal, body, idempotency_key=idempotency_key
    )
    return _sale_response(sale)


@router.post("/sales/quotes", response_model=BraceletQuoteResponse)
def quote_standard_sale(
    body: StandardSaleQuoteRequest, principal: CurrentPrincipal, session: DbSession
) -> BraceletQuoteResponse:
    quote = SalesService(session).quote_standard(principal, body)
    priced_lines = cast(list[PricedLine], quote["lines"])
    lines = [
        PricedLineResponse(
            product_id=line.product_id,
            sku=line.sku,
            name=line.name,
            quantity_units=line.quantity_units,
            quantity_grams=line.quantity_grams,
            unit_price=line.unit_price,
            line_total=line.line_total,
            is_assembly_charge=line.is_assembly_charge,
        )
        for line in priced_lines
    ]
    return BraceletQuoteResponse(
        customer_id=body.customer_id,
        currency_code="LKR",
        lines=lines,
        subtotal=cast(Decimal, quote["subtotal"]),
        discount_total=cast(Decimal, quote["discount_total"]),
        tax_total=cast(Decimal, quote["tax_total"]),
        total=cast(Decimal, quote["total"]),
    )


@router.post("/sales/finalize", response_model=SaleResponse)
def finalize_standard_sale(
    body: StandardSaleFinalizeRequest,
    principal: CurrentPrincipal,
    session: DbSession,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> SaleResponse:
    if not idempotency_key:
        raise AppError(
            status_code=422,
            title="Validation Error",
            detail="Idempotency-Key header is required",
        )
    sale = SalesService(session).finalize_standard(
        principal, body, idempotency_key=idempotency_key
    )
    return _sale_response(sale)


@router.get("/sales", response_model=Page[SaleResponse])
def list_sales(
    principal: CurrentPrincipal,
    session: DbSession,
    customer_id: uuid.UUID | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
) -> Page[SaleResponse]:
    rows, total = SalesService(session).search_sales(
        principal, customer_id=customer_id, page=page, page_size=page_size
    )
    return Page(
        data=[_sale_response(row) for row in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/sales/{sale_id}", response_model=SaleResponse)
def get_sale(sale_id: uuid.UUID, principal: CurrentPrincipal, session: DbSession) -> SaleResponse:
    sale = SalesService(session).get_sale(principal, sale_id)
    return _sale_response(sale)


@router.post("/sales/{sale_id}/cancel", response_model=SaleResponse)
def cancel_sale(sale_id: uuid.UUID, principal: CurrentPrincipal, session: DbSession) -> SaleResponse:
    sale = SalesService(session).cancel_sale(principal, sale_id)
    return _sale_response(sale)


@router.post("/sales/{sale_id}/refunds")
def refund_sale(
    sale_id: uuid.UUID,
    body: RefundCreateRequest,
    principal: CurrentPrincipal,
    session: DbSession,
) -> dict[str, str]:
    refund = SalesService(session).create_refund(principal, sale_id, body)
    return {"refund_id": str(refund.id), "status": refund.status, "amount": str(refund.amount)}
