"""Inventory API routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Query

from app.api.deps import CurrentPrincipal, DbSession
from app.modules.inventory.schemas import (
    InventoryMovementResponse,
    LowStockItem,
    StockAdjustmentCreate,
)
from app.modules.inventory.service import InventoryService
from app.schemas.common import Page

router = APIRouter(prefix="/v1/inventory", tags=["inventory"])


@router.post("/adjustments", response_model=InventoryMovementResponse)
def adjust_stock(
    body: StockAdjustmentCreate, principal: CurrentPrincipal, session: DbSession
) -> InventoryMovementResponse:
    movement = InventoryService(session).adjust(principal, body)
    return InventoryMovementResponse.model_validate(movement)


@router.get("/movements", response_model=Page[InventoryMovementResponse])
def list_movements(
    principal: CurrentPrincipal,
    session: DbSession,
    product_id: uuid.UUID | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
) -> Page[InventoryMovementResponse]:
    rows, total = InventoryService(session).list_movements(
        principal, product_id=product_id, page=page, page_size=page_size
    )
    return Page(
        data=[InventoryMovementResponse.model_validate(r) for r in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.get("/low-stock", response_model=list[LowStockItem])
def low_stock(principal: CurrentPrincipal, session: DbSession) -> list[LowStockItem]:
    return InventoryService(session).low_stock(principal)
