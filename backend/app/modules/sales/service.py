"""Bracelet quoting and atomic sale finalization."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.enums import (
    AuthorizationCodePurpose,
    CatalogStatus,
    InventoryMovementType,
    InvoiceStatus,
    PaymentMethod,
    ReconciliationStatus,
    RefundStatus,
    SaleStatus,
    SaleType,
    UnitType,
)
from app.core.errors import AppError
from app.models.catalog import Product
from app.models.customer import Customer
from app.models.inventory import InventoryMovement
from app.models.invoice import Invoice, InvoiceNumberSequence
from app.models.sales import BraceletComponent, Payment, Refund, Sale, SaleItem
from app.modules.audit.service import AuditService
from app.modules.auth.codes import AuthorizationCodeService
from app.modules.auth.principal import Principal
from app.modules.sales.pricing import (
    PricedLine,
    apply_discount,
    line_total_grams,
    line_total_units,
    money,
    sale_total,
    weight,
)
from app.modules.sales.schemas import (
    BraceletComponentInput,
    BraceletFinalizeRequest,
    BraceletQuoteRequest,
    DiscountInput,
    PaymentInput,
    RefundCreateRequest,
    StandardSaleFinalizeRequest,
    StandardSaleLineInput,
    StandardSaleQuoteRequest,
)


class SalesService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditService(session)
        self.auth_codes = AuthorizationCodeService(session)

    def quote_bracelet(self, principal: Principal, data: BraceletQuoteRequest) -> dict[str, object]:
        principal.require_permission("sales:write")
        self._require_customer(data.customer_id)
        priced = self._price_bracelet_lines(
            components=data.components,
            assembly_product_id=data.assembly_product_id,
            lock=False,
        )
        return self._quote_dict(data.customer_id, priced, data.discount, redeem=False, principal=principal)

    def finalize_bracelet(
        self,
        principal: Principal,
        data: BraceletFinalizeRequest,
        *,
        idempotency_key: str,
    ) -> Sale:
        principal.require_permission("sales:write")
        key = idempotency_key.strip()
        if not key:
            raise AppError(status_code=422, title="Validation Error", detail="Idempotency-Key is required")

        existing = self.session.scalars(select(Sale).where(Sale.idempotency_key == key)).first()
        if existing is not None:
            return self.get_sale(principal, existing.id)

        self._require_customer(data.customer_id)
        priced = self._price_bracelet_lines(
            components=data.components,
            assembly_product_id=data.assembly_product_id,
            lock=True,
        )
        quote = self._quote_dict(
            data.customer_id, priced, data.discount, redeem=True, principal=principal
        )
        self._assert_payments_cover_total(data.payments, Decimal(str(quote["total"])))

        # Deduct stock under row locks already held from pricing lock path.
        for line in priced:
            self._deduct_stock(product_id=line.product_id, line=line, principal=principal)

        sale = Sale(
            sale_number=self._next_sale_number(),
            customer_id=data.customer_id,
            status=SaleStatus.COMPLETED.value,
            sale_type=SaleType.CUSTOM_BRACELET.value,
            subtotal=Decimal(str(quote["subtotal"])),
            discount_total=Decimal(str(quote["discount_total"])),
            tax_total=Decimal("0.00"),
            total=Decimal(str(quote["total"])),
            currency_code="LKR",
            idempotency_key=key,
            discount_authorization_code_id=quote.get("discount_authorization_code_id"),
            created_by=principal.user_id,
            completed_at=datetime.now(UTC),
        )
        self.session.add(sale)
        self.session.flush()

        for line in priced:
            self.session.add(
                SaleItem(
                    sale_id=sale.id,
                    product_id=line.product_id,
                    sku=line.sku,
                    name=line.name,
                    quantity_units=line.quantity_units,
                    quantity_grams=line.quantity_grams,
                    unit_price=line.unit_price,
                    line_discount=Decimal("0.00"),
                    line_tax=Decimal("0.00"),
                    line_total=line.line_total,
                )
            )
            self.session.add(
                BraceletComponent(
                    sale_id=sale.id,
                    product_id=line.product_id,
                    quantity_units=line.quantity_units,
                    quantity_grams=line.quantity_grams,
                    unit_price_snapshot=line.unit_price,
                    line_total_snapshot=line.line_total,
                    is_assembly_charge=line.is_assembly_charge,
                )
            )

        now = datetime.now(UTC)
        for payment in data.payments:
            self.session.add(
                Payment(
                    sale_id=sale.id,
                    method=payment.method,
                    amount=money(payment.amount),
                    currency_code="LKR",
                    external_reference=payment.external_reference,
                    paid_at=now,
                    reconciliation_status=ReconciliationStatus.UNRECONCILED.value,
                    recorded_by=principal.user_id,
                )
            )

        invoice = Invoice(
            invoice_number=self._next_invoice_number(),
            sale_id=sale.id,
            status=InvoiceStatus.PENDING_GENERATION.value,
            total_snapshot=sale.total,
            currency_code="LKR",
            issued_at=now,
        )
        self.session.add(invoice)
        self.session.flush()
        self._enqueue_invoice(invoice.id)

        discount_code_id = quote.get("discount_authorization_code_id")
        if isinstance(discount_code_id, uuid.UUID):
            from app.models.authorization_code import AuthorizationCode

            code_row = self.session.get(AuthorizationCode, discount_code_id)
            if code_row is not None:
                code_row.redeemed_for_type = "sale"
                code_row.redeemed_for_id = sale.id

        self.audit.record(
            principal=principal,
            action="sale.finalize_bracelet",
            entity_type="sale",
            entity_id=sale.id,
            after={
                "total": str(sale.total),
                "invoice_number": invoice.invoice_number,
                "idempotency_key": key,
            },
        )
        return self.get_sale(principal, sale.id)

    def quote_standard(self, principal: Principal, data: StandardSaleQuoteRequest) -> dict[str, object]:
        principal.require_permission("sales:write")
        self._require_customer(data.customer_id)
        priced = self._price_standard_lines(lines=data.lines, lock=False)
        return self._quote_dict(data.customer_id, priced, data.discount, redeem=False, principal=principal)

    def finalize_standard(
        self,
        principal: Principal,
        data: StandardSaleFinalizeRequest,
        *,
        idempotency_key: str,
    ) -> Sale:
        principal.require_permission("sales:write")
        key = idempotency_key.strip()
        if not key:
            raise AppError(status_code=422, title="Validation Error", detail="Idempotency-Key is required")

        existing = self.session.scalars(select(Sale).where(Sale.idempotency_key == key)).first()
        if existing is not None:
            return self.get_sale(principal, existing.id)

        self._require_customer(data.customer_id)
        priced = self._price_standard_lines(lines=data.lines, lock=True)
        quote = self._quote_dict(
            data.customer_id, priced, data.discount, redeem=True, principal=principal
        )
        self._assert_payments_cover_total(data.payments, Decimal(str(quote["total"])))

        for line in priced:
            self._deduct_stock(product_id=line.product_id, line=line, principal=principal)

        sale = Sale(
            sale_number=self._next_sale_number(),
            customer_id=data.customer_id,
            status=SaleStatus.COMPLETED.value,
            sale_type=SaleType.STANDARD.value,
            subtotal=Decimal(str(quote["subtotal"])),
            discount_total=Decimal(str(quote["discount_total"])),
            tax_total=Decimal("0.00"),
            total=Decimal(str(quote["total"])),
            currency_code="LKR",
            idempotency_key=key,
            discount_authorization_code_id=quote.get("discount_authorization_code_id"),
            created_by=principal.user_id,
            completed_at=datetime.now(UTC),
        )
        self.session.add(sale)
        self.session.flush()

        for line in priced:
            self.session.add(
                SaleItem(
                    sale_id=sale.id,
                    product_id=line.product_id,
                    sku=line.sku,
                    name=line.name,
                    quantity_units=line.quantity_units,
                    quantity_grams=line.quantity_grams,
                    unit_price=line.unit_price,
                    line_discount=Decimal("0.00"),
                    line_tax=Decimal("0.00"),
                    line_total=line.line_total,
                )
            )

        now = datetime.now(UTC)
        for payment in data.payments:
            self.session.add(
                Payment(
                    sale_id=sale.id,
                    method=payment.method,
                    amount=money(payment.amount),
                    currency_code="LKR",
                    external_reference=payment.external_reference,
                    paid_at=now,
                    reconciliation_status=ReconciliationStatus.UNRECONCILED.value,
                    recorded_by=principal.user_id,
                )
            )

        invoice = Invoice(
            invoice_number=self._next_invoice_number(),
            sale_id=sale.id,
            status=InvoiceStatus.PENDING_GENERATION.value,
            total_snapshot=sale.total,
            currency_code="LKR",
            issued_at=now,
        )
        self.session.add(invoice)
        self.session.flush()
        self._enqueue_invoice(invoice.id)

        discount_code_id = quote.get("discount_authorization_code_id")
        if isinstance(discount_code_id, uuid.UUID):
            from app.models.authorization_code import AuthorizationCode

            code_row = self.session.get(AuthorizationCode, discount_code_id)
            if code_row is not None:
                code_row.redeemed_for_type = "sale"
                code_row.redeemed_for_id = sale.id

        self.audit.record(
            principal=principal,
            action="sale.finalize_standard",
            entity_type="sale",
            entity_id=sale.id,
            after={
                "total": str(sale.total),
                "invoice_number": invoice.invoice_number,
                "idempotency_key": key,
            },
        )
        return self.get_sale(principal, sale.id)

    def get_sale(self, principal: Principal, sale_id: uuid.UUID) -> Sale:
        sale = self.session.scalars(
            select(Sale)
            .where(Sale.id == sale_id)
            .options(
                selectinload(Sale.items),
                selectinload(Sale.payments),
                selectinload(Sale.invoice),
            )
        ).first()
        if sale is None:
            raise AppError(status_code=404, title="Not Found", detail="Sale not found")
        self._authorize_sale_read(principal, sale)
        return sale

    def search_sales(
        self,
        principal: Principal,
        *,
        customer_id: uuid.UUID | None,
        page: int,
        page_size: int,
    ) -> tuple[list[Sale], int]:
        if principal.is_customer_only():
            if principal.customer_id is None:
                return [], 0
            customer_id = principal.customer_id
        else:
            principal.require_permission("sales:read")

        stmt = select(Sale)
        count_stmt = select(func.count()).select_from(Sale)
        if customer_id is not None:
            stmt = stmt.where(Sale.customer_id == customer_id)
            count_stmt = count_stmt.where(Sale.customer_id == customer_id)
        total = int(self.session.scalar(count_stmt) or 0)
        rows = list(
            self.session.scalars(
                stmt.options(
                    selectinload(Sale.items),
                    selectinload(Sale.payments),
                    selectinload(Sale.invoice),
                )
                .order_by(Sale.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return rows, total

    def cancel_sale(self, principal: Principal, sale_id: uuid.UUID) -> Sale:
        principal.require_permission("sales:cancel")
        sale = self.session.scalars(select(Sale).where(Sale.id == sale_id).with_for_update()).first()
        if sale is None:
            raise AppError(status_code=404, title="Not Found", detail="Sale not found")
        if sale.status != SaleStatus.DRAFT.value:
            raise AppError(
                status_code=409,
                title="Conflict",
                detail="Only draft sales can be cancelled; completed sales require refunds",
            )
        sale.status = SaleStatus.CANCELLED.value
        self.session.flush()
        return self.get_sale(principal, sale.id)

    def create_refund(
        self, principal: Principal, sale_id: uuid.UUID, data: RefundCreateRequest
    ) -> Refund:
        principal.require_permission("refunds:write")
        sale = self.session.scalars(select(Sale).where(Sale.id == sale_id).with_for_update()).first()
        if sale is None:
            raise AppError(status_code=404, title="Not Found", detail="Sale not found")
        if sale.status != SaleStatus.COMPLETED.value:
            raise AppError(status_code=409, title="Conflict", detail="Only completed sales can be refunded")

        prior = self.session.scalar(
            select(func.coalesce(func.sum(Refund.amount), 0)).where(
                Refund.sale_id == sale.id, Refund.status == RefundStatus.COMPLETED.value
            )
        )
        already = money(Decimal(str(prior or 0)))
        amount = money(data.amount)
        if already + amount > sale.total:
            raise AppError(status_code=409, title="Conflict", detail="Refund exceeds refundable amount")

        code = self.auth_codes.redeem(
            principal=principal,
            plaintext_code=data.authorization_code,
            purpose=AuthorizationCodePurpose.REFUND.value,
            amount=amount,
            for_type="sale",
            for_id=sale.id,
        )
        refund = Refund(
            sale_id=sale.id,
            amount=amount,
            reason=data.reason,
            status=RefundStatus.COMPLETED.value,
            authorization_code_id=code.id,
            approved_by=principal.user_id,
            created_by=principal.user_id,
        )
        self.session.add(refund)
        self.session.flush()
        self.audit.record(
            principal=principal,
            action="sale.refund",
            entity_type="sale",
            entity_id=sale.id,
            after={"amount": str(amount), "refund_id": str(refund.id)},
        )
        return refund

    def _authorize_sale_read(self, principal: Principal, sale: Sale) -> None:
        if principal.is_customer_only():
            if principal.customer_id != sale.customer_id:
                raise AppError(status_code=403, title="Forbidden", detail="Access to this sale is denied")
            return
        principal.require_permission("sales:read")

    def _require_customer(self, customer_id: uuid.UUID) -> Customer:
        customer = self.session.get(Customer, customer_id)
        if customer is None:
            raise AppError(status_code=404, title="Not Found", detail="Customer not found")
        return customer

    def _price_standard_lines(
        self,
        *,
        lines: list[StandardSaleLineInput],
        lock: bool,
    ) -> list[PricedLine]:
        product_ids = [line.product_id for line in lines]
        stmt = select(Product).where(Product.id.in_(product_ids))
        if lock:
            stmt = stmt.with_for_update()
        products = {p.id: p for p in self.session.scalars(stmt).all()}

        priced: list[PricedLine] = []
        for line in lines:
            product = products.get(line.product_id)
            if product is None or product.status != CatalogStatus.ACTIVE.value:
                raise AppError(status_code=422, title="Validation Error", detail="Invalid sale product")

            if product.unit_type == UnitType.SERVICE.value:
                if line.quantity_units is None or product.selling_price is None:
                    raise AppError(
                        status_code=422,
                        title="Validation Error",
                        detail=f"Service {product.sku} requires quantity_units",
                    )
                if line.quantity_grams is not None:
                    raise AppError(
                        status_code=422,
                        title="Validation Error",
                        detail=f"Service {product.sku} cannot use quantity_grams",
                    )
                unit_price = money(product.selling_price)
                total = line_total_units(unit_price=unit_price, quantity_units=line.quantity_units)
                priced.append(
                    PricedLine(
                        product_id=product.id,
                        sku=product.sku,
                        name=product.name,
                        quantity_units=line.quantity_units,
                        quantity_grams=None,
                        unit_price=unit_price,
                        line_total=total,
                    )
                )
                continue

            if line.quantity_units is not None:
                if product.unit_type != UnitType.UNIT_BASED.value or product.selling_price is None:
                    raise AppError(
                        status_code=422,
                        title="Validation Error",
                        detail=f"Product {product.sku} is not unit-priced",
                    )
                if lock:
                    assert product.stock_on_hand_units is not None
                    if product.stock_on_hand_units < line.quantity_units:
                        raise AppError(
                            status_code=409,
                            title="Conflict",
                            detail=f"Insufficient stock for {product.sku}",
                        )
                unit_price = money(product.selling_price)
                total = line_total_units(unit_price=unit_price, quantity_units=line.quantity_units)
                priced.append(
                    PricedLine(
                        product_id=product.id,
                        sku=product.sku,
                        name=product.name,
                        quantity_units=line.quantity_units,
                        quantity_grams=None,
                        unit_price=unit_price,
                        line_total=total,
                    )
                )
            else:
                assert line.quantity_grams is not None
                if product.unit_type != UnitType.WEIGHT_BASED.value or product.price_per_gram is None:
                    raise AppError(
                        status_code=422,
                        title="Validation Error",
                        detail=f"Product {product.sku} is not weight-priced",
                    )
                qty = weight(line.quantity_grams)
                if lock:
                    assert product.stock_on_hand_grams is not None
                    if Decimal(product.stock_on_hand_grams) < qty:
                        raise AppError(
                            status_code=409,
                            title="Conflict",
                            detail=f"Insufficient stock for {product.sku}",
                        )
                unit_price = money(product.price_per_gram)
                total = line_total_grams(price_per_gram=unit_price, quantity_grams=qty)
                priced.append(
                    PricedLine(
                        product_id=product.id,
                        sku=product.sku,
                        name=product.name,
                        quantity_units=None,
                        quantity_grams=qty,
                        unit_price=unit_price,
                        line_total=total,
                    )
                )
        return priced

    def _price_bracelet_lines(
        self,
        *,
        components: list[BraceletComponentInput],
        assembly_product_id: uuid.UUID | None,
        lock: bool,
    ) -> list[PricedLine]:
        lines: list[PricedLine] = []
        product_ids = [c.product_id for c in components]
        if assembly_product_id is not None:
            product_ids.append(assembly_product_id)

        stmt = select(Product).where(Product.id.in_(product_ids))
        if lock:
            stmt = stmt.with_for_update()
        products = {p.id: p for p in self.session.scalars(stmt).all()}

        for component in components:
            product = products.get(component.product_id)
            if product is None or product.status != CatalogStatus.ACTIVE.value:
                raise AppError(status_code=422, title="Validation Error", detail="Invalid component product")
            if component.quantity_units is not None:
                if product.unit_type != UnitType.UNIT_BASED.value or product.selling_price is None:
                    raise AppError(
                        status_code=422,
                        title="Validation Error",
                        detail=f"Product {product.sku} is not unit-priced",
                    )
                if lock:
                    assert product.stock_on_hand_units is not None
                    if product.stock_on_hand_units < component.quantity_units:
                        raise AppError(
                            status_code=409,
                            title="Conflict",
                            detail=f"Insufficient stock for {product.sku}",
                        )
                unit_price = money(product.selling_price)
                total = line_total_units(unit_price=unit_price, quantity_units=component.quantity_units)
                lines.append(
                    PricedLine(
                        product_id=product.id,
                        sku=product.sku,
                        name=product.name,
                        quantity_units=component.quantity_units,
                        quantity_grams=None,
                        unit_price=unit_price,
                        line_total=total,
                    )
                )
            else:
                assert component.quantity_grams is not None
                if product.unit_type != UnitType.WEIGHT_BASED.value or product.price_per_gram is None:
                    raise AppError(
                        status_code=422,
                        title="Validation Error",
                        detail=f"Product {product.sku} is not weight-priced",
                    )
                qty = weight(component.quantity_grams)
                if lock:
                    assert product.stock_on_hand_grams is not None
                    if Decimal(product.stock_on_hand_grams) < qty:
                        raise AppError(
                            status_code=409,
                            title="Conflict",
                            detail=f"Insufficient stock for {product.sku}",
                        )
                unit_price = money(product.price_per_gram)
                total = line_total_grams(price_per_gram=unit_price, quantity_grams=qty)
                lines.append(
                    PricedLine(
                        product_id=product.id,
                        sku=product.sku,
                        name=product.name,
                        quantity_units=None,
                        quantity_grams=qty,
                        unit_price=unit_price,
                        line_total=total,
                    )
                )

        if assembly_product_id is not None:
            product = products.get(assembly_product_id)
            if product is None or product.status != CatalogStatus.ACTIVE.value:
                raise AppError(status_code=422, title="Validation Error", detail="Invalid assembly product")
            if product.unit_type != UnitType.UNIT_BASED.value or product.selling_price is None:
                raise AppError(
                    status_code=422,
                    title="Validation Error",
                    detail="Assembly charge must be a unit-based product",
                )
            if lock:
                assert product.stock_on_hand_units is not None
                if product.stock_on_hand_units < 1:
                    raise AppError(
                        status_code=409,
                        title="Conflict",
                        detail=f"Insufficient stock for assembly SKU {product.sku}",
                    )
            unit_price = money(product.selling_price)
            lines.append(
                PricedLine(
                    product_id=product.id,
                    sku=product.sku,
                    name=product.name,
                    quantity_units=1,
                    quantity_grams=None,
                    unit_price=unit_price,
                    line_total=unit_price,
                    is_assembly_charge=True,
                )
            )
        return lines

    def _quote_dict(
        self,
        customer_id: uuid.UUID,
        priced: list[PricedLine],
        discount: DiscountInput | None,
        *,
        redeem: bool,
        principal: Principal,
    ) -> dict[str, object]:
        subtotal = money(sum((line.line_total for line in priced), Decimal("0.00")))
        discount_total = money("0.00")
        discount_code_id: uuid.UUID | None = None
        if discount is not None:
            try:
                discount_total = apply_discount(
                    subtotal=subtotal,
                    discount_type=discount.type,
                    discount_value=discount.value,
                )
            except ValueError as exc:
                raise AppError(status_code=422, title="Validation Error", detail=str(exc)) from exc
            percent = discount.value if discount.type == "percent" else None
            amount = discount_total if discount.type == "amount" else discount_total
            if redeem:
                code = self.auth_codes.redeem(
                    principal=principal,
                    plaintext_code=discount.authorization_code,
                    purpose=AuthorizationCodePurpose.DISCOUNT.value,
                    amount=amount,
                    percent=percent,
                    for_type="sale_discount",
                    for_id=customer_id,
                )
                discount_code_id = code.id
            else:
                # Quote path: validate code exists/usable without consuming.
                self._validate_discount_code_preview(
                    principal=principal,
                    plaintext_code=discount.authorization_code,
                    amount=amount,
                    percent=percent,
                )

        total = sale_total(subtotal=subtotal, discount_total=discount_total)
        return {
            "customer_id": customer_id,
            "currency_code": "LKR",
            "lines": priced,
            "subtotal": subtotal,
            "discount_total": discount_total,
            "tax_total": money("0.00"),
            "total": total,
            "discount_authorization_code_id": discount_code_id,
        }

    def _validate_discount_code_preview(
        self,
        *,
        principal: Principal,
        plaintext_code: str,
        amount: Decimal,
        percent: Decimal | None,
    ) -> None:
        from app.models.authorization_code import AuthorizationCode
        from app.modules.auth.codes import hash_authorization_code

        _ = principal
        code_hash = hash_authorization_code(plaintext_code)
        row = self.session.scalars(
            select(AuthorizationCode).where(AuthorizationCode.code_hash == code_hash)
        ).first()
        if row is None:
            raise AppError(status_code=403, title="Forbidden", detail="Invalid authorization code")
        if row.purpose != AuthorizationCodePurpose.DISCOUNT.value:
            raise AppError(status_code=403, title="Forbidden", detail="Authorization code purpose mismatch")
        if row.redeemed_at is not None:
            raise AppError(status_code=403, title="Forbidden", detail="Authorization code already used")
        if row.expires_at <= datetime.now(UTC):
            raise AppError(status_code=403, title="Forbidden", detail="Authorization code expired")
        if row.max_amount is not None and amount > row.max_amount:
            raise AppError(status_code=403, title="Forbidden", detail="Amount exceeds code limit")
        if row.max_percent is not None and percent is not None and percent > row.max_percent:
            raise AppError(status_code=403, title="Forbidden", detail="Percent exceeds code limit")

    def _deduct_stock(self, *, product_id: uuid.UUID, line: PricedLine, principal: Principal) -> None:
        product = self.session.scalars(
            select(Product).where(Product.id == product_id).with_for_update()
        ).first()
        if product is None:
            raise AppError(status_code=404, title="Not Found", detail="Product not found during deduction")
        if product.unit_type == UnitType.SERVICE.value:
            return

        if line.quantity_units is not None:
            assert product.stock_on_hand_units is not None
            new_units = product.stock_on_hand_units - line.quantity_units
            if new_units < 0:
                raise AppError(
                    status_code=409,
                    title="Conflict",
                    detail=f"Insufficient stock for {product.sku}",
                )
            product.stock_on_hand_units = new_units
            movement = InventoryMovement(
                product_id=product.id,
                movement_type=InventoryMovementType.SALE.value,
                quantity_units=-line.quantity_units,
                quantity_grams=None,
                unit_cost_snapshot=product.purchase_cost,
                reference_type="sale",
                reason="Sale deduction",
                created_by=principal.user_id,
            )
        else:
            assert line.quantity_grams is not None and product.stock_on_hand_grams is not None
            new_grams = Decimal(product.stock_on_hand_grams) - Decimal(line.quantity_grams)
            if new_grams < 0:
                raise AppError(
                    status_code=409,
                    title="Conflict",
                    detail=f"Insufficient stock for {product.sku}",
                )
            product.stock_on_hand_grams = new_grams
            movement = InventoryMovement(
                product_id=product.id,
                movement_type=InventoryMovementType.SALE.value,
                quantity_units=None,
                quantity_grams=-Decimal(line.quantity_grams),
                unit_cost_snapshot=product.purchase_cost,
                reference_type="sale",
                reason="Sale deduction",
                created_by=principal.user_id,
            )
        product.version += 1
        self.session.add(movement)

    def _assert_payments_cover_total(self, payments: list[PaymentInput], total: Decimal) -> None:
        paid = money(sum((money(p.amount) for p in payments), Decimal("0.00")))
        if paid != money(total):
            raise AppError(
                status_code=422,
                title="Validation Error",
                detail="Payment amounts must equal sale total (full payment required)",
            )
        for payment in payments:
            if payment.method not in {m.value for m in PaymentMethod}:
                raise AppError(status_code=422, title="Validation Error", detail="Invalid payment method")

    def _enqueue_invoice(self, invoice_id: uuid.UUID) -> None:
        from app.modules.invoices.service import InvoiceService

        InvoiceService(self.session).enqueue_after_finalize(invoice_id)

    def _next_sale_number(self) -> str:
        year = datetime.now(UTC).year
        count = self.session.scalar(select(func.count()).select_from(Sale)) or 0
        return f"CSHA-S-{year}-{count + 1:06d}"

    def _next_invoice_number(self) -> str:
        year = datetime.now(UTC).year
        seq = self.session.scalars(
            select(InvoiceNumberSequence).where(InvoiceNumberSequence.year == year).with_for_update()
        ).first()
        if seq is None:
            seq = InvoiceNumberSequence(year=year, last_value=0)
            self.session.add(seq)
            self.session.flush()
        seq.last_value += 1
        self.session.flush()
        return f"CSHA-{year}-{seq.last_value:06d}"
