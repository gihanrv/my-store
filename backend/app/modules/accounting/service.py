"""Expense recording and payment reconciliation status updates."""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import ReconciliationStatus
from app.core.errors import AppError
from app.models.accounting import Expense
from app.models.sales import Payment
from app.modules.accounting.schemas import ExpenseCreate, PaymentReconcileRequest
from app.modules.audit.service import AuditService
from app.modules.auth.principal import Principal
from app.modules.sales.pricing import money


class AccountingService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditService(session)

    def create_expense(self, principal: Principal, data: ExpenseCreate) -> Expense:
        principal.require_permission("expenses:write")
        expense = Expense(
            amount=money(data.amount),
            currency_code="LKR",
            category=data.category.strip(),
            incurred_on=data.incurred_on,
            notes=data.notes.strip() if data.notes else None,
            recorded_by=principal.user_id,
        )
        if not expense.category:
            raise AppError(status_code=422, title="Validation Error", detail="category is required")
        self.session.add(expense)
        self.session.flush()
        self.audit.record(
            principal=principal,
            action="expense.create",
            entity_type="expense",
            entity_id=expense.id,
            after={
                "amount": str(expense.amount),
                "category": expense.category,
                "incurred_on": expense.incurred_on.isoformat(),
            },
        )
        return expense

    def search_expenses(
        self,
        principal: Principal,
        *,
        category: str | None,
        date_from: date | None,
        date_to: date | None,
        page: int,
        page_size: int,
    ) -> tuple[list[Expense], int]:
        principal.require_permission("expenses:read")
        stmt = select(Expense)
        count_stmt = select(func.count()).select_from(Expense)
        if category:
            stmt = stmt.where(Expense.category == category)
            count_stmt = count_stmt.where(Expense.category == category)
        if date_from is not None:
            stmt = stmt.where(Expense.incurred_on >= date_from)
            count_stmt = count_stmt.where(Expense.incurred_on >= date_from)
        if date_to is not None:
            stmt = stmt.where(Expense.incurred_on <= date_to)
            count_stmt = count_stmt.where(Expense.incurred_on <= date_to)
        total = int(self.session.scalar(count_stmt) or 0)
        rows = list(
            self.session.scalars(
                stmt.order_by(Expense.incurred_on.desc(), Expense.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return rows, total

    def reconcile_payments(
        self, principal: Principal, data: PaymentReconcileRequest
    ) -> tuple[int, list[uuid.UUID]]:
        principal.require_permission("payments:reconcile")
        if data.status not in {
            ReconciliationStatus.RECONCILED.value,
            ReconciliationStatus.DISPUTED.value,
        }:
            raise AppError(status_code=422, title="Validation Error", detail="Invalid status")

        payments = list(
            self.session.scalars(
                select(Payment).where(Payment.id.in_(data.payment_ids)).with_for_update()
            ).all()
        )
        found = {p.id for p in payments}
        missing = [pid for pid in data.payment_ids if pid not in found]
        if missing:
            raise AppError(
                status_code=404,
                title="Not Found",
                detail=f"Payment not found: {missing[0]}",
            )

        for payment in payments:
            # Amounts remain immutable; only reconciliation_status changes.
            payment.reconciliation_status = data.status
        self.session.flush()
        self.audit.record(
            principal=principal,
            action="payment.reconcile",
            entity_type="payment",
            entity_id=payments[0].id,
            after={
                "status": data.status,
                "payment_ids": [str(pid) for pid in data.payment_ids],
                "count": len(payments),
            },
        )
        return len(payments), list(data.payment_ids)
