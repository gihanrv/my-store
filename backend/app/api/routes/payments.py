"""Payment reconciliation routes (status-only updates)."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentPrincipal, DbSession
from app.modules.accounting.schemas import PaymentReconcileRequest, PaymentReconcileResult
from app.modules.accounting.service import AccountingService

router = APIRouter(prefix="/v1/payments", tags=["payments"])


@router.post("/reconcile", response_model=PaymentReconcileResult)
def reconcile_payments(
    body: PaymentReconcileRequest, principal: CurrentPrincipal, session: DbSession
) -> PaymentReconcileResult:
    updated, payment_ids = AccountingService(session).reconcile_payments(principal, body)
    return PaymentReconcileResult(updated=updated, status=body.status, payment_ids=payment_ids)
