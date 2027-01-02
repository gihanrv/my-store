"""Inventory adjustment services with concurrency-safe stock updates."""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import CatalogStatus, InventoryMovementType, UnitType
from app.core.errors import AppError
from app.models.catalog import Product
from app.models.inventory import InventoryMovement
from app.modules.audit.service import AuditService
from app.modules.auth.principal import Principal
from app.modules.inventory.schemas import LowStockItem, StockAdjustmentCreate
from app.modules.products.service import ProductService


class InventoryService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditService(session)

    def adjust(self, principal: Principal, data: StockAdjustmentCreate) -> InventoryMovement:
        principal.require_permission("inventory:adjust")

        product = self.session.scalars(
            select(Product).where(Product.id == data.product_id).with_for_update()
        ).first()
        if product is None:
            raise AppError(status_code=404, title="Not Found", detail="Product not found")
        if product.status != CatalogStatus.ACTIVE.value:
            raise AppError(status_code=409, title="Conflict", detail="Cannot adjust archived product")
        if product.unit_type == UnitType.SERVICE.value:
            raise AppError(
                status_code=422,
                title="Validation Error",
                detail="SERVICE offerings do not track inventory",
            )

        if data.quantity_units is not None:
            if product.unit_type != UnitType.UNIT_BASED.value:
                raise AppError(
                    status_code=422,
                    title="Validation Error",
                    detail="Unit quantity not valid for weight-based product",
                )
            assert product.stock_on_hand_units is not None
            new_units = product.stock_on_hand_units + data.quantity_units
            if new_units < 0:
                raise AppError(
                    status_code=409,
                    title="Conflict",
                    detail="Insufficient stock; negative inventory is not allowed",
                )
            product.stock_on_hand_units = new_units
            qty_units = data.quantity_units
            qty_grams: Decimal | None = None
        else:
            if product.unit_type != UnitType.WEIGHT_BASED.value:
                raise AppError(
                    status_code=422,
                    title="Validation Error",
                    detail="Gram quantity not valid for unit-based product",
                )
            assert product.stock_on_hand_grams is not None and data.quantity_grams is not None
            new_grams = Decimal(product.stock_on_hand_grams) + Decimal(data.quantity_grams)
            if new_grams < 0:
                raise AppError(
                    status_code=409,
                    title="Conflict",
                    detail="Insufficient stock; negative inventory is not allowed",
                )
            product.stock_on_hand_grams = new_grams
            qty_units = None
            qty_grams = Decimal(data.quantity_grams)

        product.version += 1
        movement = InventoryMovement(
            product_id=product.id,
            movement_type=InventoryMovementType.ADJUSTMENT.value,
            quantity_units=qty_units,
            quantity_grams=qty_grams,
            unit_cost_snapshot=product.purchase_cost,
            reference_type="manual_adjustment",
            reason=data.reason,
            created_by=principal.user_id,
        )
        self.session.add(movement)
        self.session.flush()
        self.audit.record(
            principal=principal,
            action="inventory.adjust",
            entity_type="product",
            entity_id=product.id,
            after={
                "quantity_units": qty_units,
                "quantity_grams": str(qty_grams) if qty_grams is not None else None,
            },
        )
        return movement

    def list_movements(
        self,
        principal: Principal,
        *,
        product_id: uuid.UUID | None,
        page: int,
        page_size: int,
    ) -> tuple[list[InventoryMovement], int]:
        principal.require_permission("inventory:read")
        stmt = select(InventoryMovement)
        if product_id:
            stmt = stmt.where(InventoryMovement.product_id == product_id)
        count_stmt = select(func.count()).select_from(InventoryMovement)
        if product_id:
            count_stmt = count_stmt.where(InventoryMovement.product_id == product_id)
        total = int(self.session.scalar(count_stmt) or 0)
        rows = list(
            self.session.scalars(
                stmt.order_by(InventoryMovement.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return rows, total

    def low_stock(self, principal: Principal) -> list[LowStockItem]:
        principal.require_permission("inventory:read")
        products = list(
            self.session.scalars(
                select(Product).where(Product.status == CatalogStatus.ACTIVE.value)
            ).all()
        )
        items: list[LowStockItem] = []
        for product in products:
            if ProductService.is_low_stock(product):
                items.append(
                    LowStockItem(
                        product_id=product.id,
                        sku=product.sku,
                        name=product.name,
                        unit_type=product.unit_type,
                        stock_on_hand_units=product.stock_on_hand_units,
                        stock_on_hand_grams=product.stock_on_hand_grams,
                        min_stock_units=product.min_stock_units,
                        min_stock_grams=product.min_stock_grams,
                    )
                )
        return items
