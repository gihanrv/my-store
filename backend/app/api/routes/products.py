"""Product and category API routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Query

from app.api.deps import CurrentPrincipal, DbSession
from app.modules.products.schemas import (
    CategoryCreate,
    CategoryResponse,
    ProductCreate,
    ProductResponse,
    ProductUpdate,
)
from app.modules.products.service import ProductService
from app.schemas.common import Page

router = APIRouter(prefix="/v1", tags=["products"])


@router.post("/categories", response_model=CategoryResponse)
def create_category(
    body: CategoryCreate, principal: CurrentPrincipal, session: DbSession
) -> CategoryResponse:
    category = ProductService(session).create_category(principal, body)
    return CategoryResponse.model_validate(category)


@router.get("/categories", response_model=list[CategoryResponse])
def list_categories(principal: CurrentPrincipal, session: DbSession) -> list[CategoryResponse]:
    rows = ProductService(session).list_categories(principal)
    return [CategoryResponse.model_validate(r) for r in rows]


@router.post("/products", response_model=ProductResponse)
def create_product(
    body: ProductCreate, principal: CurrentPrincipal, session: DbSession
) -> ProductResponse:
    service = ProductService(session)
    product = service.create_product(principal, body)
    return service.to_response(principal, product)


@router.get("/products", response_model=Page[ProductResponse])
def list_products(
    principal: CurrentPrincipal,
    session: DbSession,
    q: str | None = None,
    category_id: uuid.UUID | None = None,
    status: str | None = None,
    unit_type: str | None = Query(default=None, pattern="^(UNIT_BASED|WEIGHT_BASED|SERVICE)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
) -> Page[ProductResponse]:
    service = ProductService(session)
    rows, total = service.search(
        principal,
        q=q,
        category_id=category_id,
        status=status,
        unit_type=unit_type,
        page=page,
        page_size=page_size,
    )
    return Page(
        data=[service.to_response(principal, r) for r in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/products/{product_id}", response_model=ProductResponse)
def get_product(
    product_id: uuid.UUID, principal: CurrentPrincipal, session: DbSession
) -> ProductResponse:
    service = ProductService(session)
    product = service.get(principal, product_id)
    return service.to_response(principal, product)


@router.patch("/products/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: uuid.UUID,
    body: ProductUpdate,
    principal: CurrentPrincipal,
    session: DbSession,
) -> ProductResponse:
    service = ProductService(session)
    product = service.update(principal, product_id, body)
    return service.to_response(principal, product)


@router.post("/products/{product_id}/archive", response_model=ProductResponse)
def archive_product(
    product_id: uuid.UUID, principal: CurrentPrincipal, session: DbSession
) -> ProductResponse:
    service = ProductService(session)
    product = service.archive(principal, product_id)
    return service.to_response(principal, product)


@router.get("/services", response_model=Page[ProductResponse])
def list_services(
    principal: CurrentPrincipal,
    session: DbSession,
    q: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> Page[ProductResponse]:
    """Convenience listing of sellable timed services for front desk."""
    service = ProductService(session)
    rows, total = service.search(
        principal,
        q=q,
        category_id=None,
        status="ACTIVE",
        unit_type="SERVICE",
        page=page,
        page_size=page_size,
    )
    return Page(
        data=[service.to_response(principal, r) for r in rows],
        page=page,
        page_size=page_size,
        total=total,
    )
