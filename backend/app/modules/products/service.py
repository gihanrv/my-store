"""Product catalog services."""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.enums import CatalogStatus, UnitType
from app.core.errors import AppError
from app.models.catalog import Category, Product
from app.modules.audit.service import AuditService
from app.modules.auth.principal import Principal
from app.modules.products.schemas import CategoryCreate, ProductCreate, ProductResponse, ProductUpdate


class ProductService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditService(session)

    def create_category(self, principal: Principal, data: CategoryCreate) -> Category:
        principal.require_permission("products:write")
        category = Category(name=data.name.strip(), status=CatalogStatus.ACTIVE.value)
        self.session.add(category)
        try:
            self.session.flush()
        except IntegrityError as exc:
            raise AppError(status_code=409, title="Conflict", detail="Category name already exists") from exc
        return category

    def list_categories(self, principal: Principal) -> list[Category]:
        principal.require_permission("products:read")
        return list(
            self.session.scalars(
                select(Category).where(Category.status == CatalogStatus.ACTIVE.value).order_by(Category.name)
            ).all()
        )

    def create_product(self, principal: Principal, data: ProductCreate) -> Product:
        principal.require_permission("products:write")
        category = self.session.get(Category, data.category_id)
        if category is None or category.status != CatalogStatus.ACTIVE.value:
            raise AppError(status_code=422, title="Validation Error", detail="Invalid category")

        product = Product(
            sku=data.sku.strip().upper(),
            name=data.name.strip(),
            description=data.description,
            category_id=data.category_id,
            supplier_id=data.supplier_id,
            unit_type=data.unit_type,
            purchase_cost=data.purchase_cost,
            selling_price=data.selling_price,
            price_per_gram=data.price_per_gram,
            stock_on_hand_units=data.stock_on_hand_units,
            stock_on_hand_grams=data.stock_on_hand_grams,
            min_stock_units=data.min_stock_units,
            min_stock_grams=data.min_stock_grams,
            duration_minutes=data.duration_minutes,
            status=CatalogStatus.ACTIVE.value,
            version=1,
        )
        self.session.add(product)
        try:
            self.session.flush()
        except IntegrityError as exc:
            raise AppError(status_code=409, title="Conflict", detail="SKU already exists") from exc

        self.audit.record(
            principal=principal,
            action="product.create",
            entity_type="product",
            entity_id=product.id,
            after={"sku": product.sku, "unit_type": product.unit_type},
        )
        return product

    def get(self, principal: Principal, product_id: uuid.UUID) -> Product:
        principal.require_permission("products:read")
        product = self.session.get(Product, product_id)
        if product is None:
            raise AppError(status_code=404, title="Not Found", detail="Product not found")
        return product

    def search(
        self,
        principal: Principal,
        *,
        q: str | None,
        category_id: uuid.UUID | None,
        status: str | None,
        unit_type: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[Product], int]:
        principal.require_permission("products:read")
        stmt = select(Product)
        count_stmt = select(func.count()).select_from(Product)
        if status:
            stmt = stmt.where(Product.status == status)
            count_stmt = count_stmt.where(Product.status == status)
        if category_id:
            stmt = stmt.where(Product.category_id == category_id)
            count_stmt = count_stmt.where(Product.category_id == category_id)
        if unit_type:
            stmt = stmt.where(Product.unit_type == unit_type)
            count_stmt = count_stmt.where(Product.unit_type == unit_type)
        if q:
            pattern = f"%{q.strip()}%"
            filt = or_(Product.name.ilike(pattern), Product.sku.ilike(pattern))
            stmt = stmt.where(filt)
            count_stmt = count_stmt.where(filt)
        total = int(self.session.scalar(count_stmt) or 0)
        rows = list(
            self.session.scalars(
                stmt.order_by(Product.name.asc()).offset((page - 1) * page_size).limit(page_size)
            ).all()
        )
        return rows, total

    def update(self, principal: Principal, product_id: uuid.UUID, data: ProductUpdate) -> Product:
        principal.require_permission("products:write")
        product = self.get(principal, product_id)
        updates = data.model_dump(exclude_unset=True)
        if "purchase_cost" in updates and not principal.has_permission("products:cost:read"):
            # Writing cost still requires products:write; reading is separate. Allow write.
            pass
        before = {"name": product.name, "selling_price": str(product.selling_price)}
        for key, value in updates.items():
            setattr(product, key, value)
        product.version += 1
        self.session.flush()
        self.audit.record(
            principal=principal,
            action="product.update",
            entity_type="product",
            entity_id=product.id,
            before=before,
            after={"name": product.name, "selling_price": str(product.selling_price)},
        )
        return product

    def archive(self, principal: Principal, product_id: uuid.UUID) -> Product:
        principal.require_permission("products:write")
        product = self.get(principal, product_id)
        product.status = CatalogStatus.ARCHIVED.value
        product.version += 1
        self.session.flush()
        self.audit.record(
            principal=principal,
            action="product.archive",
            entity_type="product",
            entity_id=product.id,
        )
        return product

    def to_response(self, principal: Principal, product: Product) -> ProductResponse:
        payload = ProductResponse.model_validate(product)
        if not principal.has_permission("products:cost:read"):
            payload.purchase_cost = None
        return payload

    @staticmethod
    def is_low_stock(product: Product) -> bool:
        if product.unit_type == UnitType.SERVICE.value:
            return False
        if product.unit_type == UnitType.UNIT_BASED.value:
            if product.min_stock_units is None or product.stock_on_hand_units is None:
                return False
            return product.stock_on_hand_units <= product.min_stock_units
        if product.min_stock_grams is None or product.stock_on_hand_grams is None:
            return False
        return Decimal(product.stock_on_hand_grams) <= Decimal(product.min_stock_grams)
