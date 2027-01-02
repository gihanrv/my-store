"""Aggregate operational financial reports from sales, payments, refunds, expenses."""

from __future__ import annotations

import csv
import io
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import RefundStatus, SaleStatus
from app.models.accounting import Expense
from app.models.sales import Payment, Refund, Sale
from app.modules.auth.principal import Principal
from app.modules.reporting.periods import PeriodWindow, business_timezone
from app.modules.reporting.schemas import (
    REPORT_DISCLAIMER,
    CategoryTotal,
    FinancialReportResponse,
    MethodTotal,
)
from app.modules.sales.pricing import money


class ReportingService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def build_report(self, principal: Principal, window: PeriodWindow) -> FinancialReportResponse:
        principal.require_permission("reports:financial:read")
        return self._aggregate(window)

    def export_csv(self, principal: Principal, window: PeriodWindow) -> str:
        principal.require_permission("reports:export")
        # Export includes financial figures; accountants/owners hold both permissions.
        principal.require_permission("reports:financial:read")
        report = self._aggregate(window)
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["metric", "value"])
        writer.writerow(["period_type", report.period_type])
        writer.writerow(["label", report.label])
        writer.writerow(["timezone", report.timezone])
        writer.writerow(["local_start_date", report.local_start_date.isoformat()])
        writer.writerow(["local_end_date", report.local_end_date.isoformat()])
        writer.writerow(["currency_code", report.currency_code])
        writer.writerow(["sales_count", report.sales_count])
        writer.writerow(["sales_gross", str(report.sales_gross)])
        writer.writerow(["discount_total", str(report.discount_total)])
        writer.writerow(["payments_total", str(report.payments_total)])
        writer.writerow(["refunds_total", str(report.refunds_total)])
        writer.writerow(["expenses_total", str(report.expenses_total)])
        writer.writerow(["net_operational", str(report.net_operational)])
        writer.writerow(["unreconciled_payments_count", report.unreconciled_payments_count])
        writer.writerow(["unreconciled_payments_amount", str(report.unreconciled_payments_amount)])
        writer.writerow(["disclaimer", report.disclaimer])
        writer.writerow([])
        writer.writerow(["payments_by_method", "count", "amount"])
        for payment_row in report.payments_by_method:
            writer.writerow([payment_row.method, payment_row.count, str(payment_row.amount)])
        writer.writerow([])
        writer.writerow(["expenses_by_category", "count", "amount"])
        for expense_row in report.expenses_by_category:
            writer.writerow([expense_row.category, expense_row.count, str(expense_row.amount)])
        return buffer.getvalue()

    def _aggregate(self, window: PeriodWindow) -> FinancialReportResponse:
        tz = business_timezone(self.session)

        sales_row = self.session.execute(
            select(
                func.count(Sale.id),
                func.coalesce(func.sum(Sale.total), 0),
                func.coalesce(func.sum(Sale.discount_total), 0),
            ).where(
                Sale.status == SaleStatus.COMPLETED.value,
                Sale.completed_at >= window.start_utc,
                Sale.completed_at < window.end_utc,
            )
        ).one()
        sales_count = int(sales_row[0] or 0)
        sales_gross = money(Decimal(str(sales_row[1] or 0)))
        discount_total = money(Decimal(str(sales_row[2] or 0)))

        payment_rows = self.session.execute(
            select(
                Payment.method,
                func.count(Payment.id),
                func.coalesce(func.sum(Payment.amount), 0),
            )
            .where(Payment.paid_at >= window.start_utc, Payment.paid_at < window.end_utc)
            .group_by(Payment.method)
            .order_by(Payment.method.asc())
        ).all()
        payments_by_method = [
            MethodTotal(
                method=str(row[0]),
                count=int(row[1] or 0),
                amount=money(Decimal(str(row[2] or 0))),
            )
            for row in payment_rows
        ]
        payments_total = money(sum((p.amount for p in payments_by_method), Decimal("0.00")))

        unrec = self.session.execute(
            select(
                func.count(Payment.id),
                func.coalesce(func.sum(Payment.amount), 0),
            ).where(
                Payment.paid_at >= window.start_utc,
                Payment.paid_at < window.end_utc,
                Payment.reconciliation_status == "UNRECONCILED",
            )
        ).one()
        unreconciled_count = int(unrec[0] or 0)
        unreconciled_amount = money(Decimal(str(unrec[1] or 0)))

        refunds_raw = self.session.scalar(
            select(func.coalesce(func.sum(Refund.amount), 0)).where(
                Refund.status == RefundStatus.COMPLETED.value,
                Refund.created_at >= window.start_utc,
                Refund.created_at < window.end_utc,
            )
        )
        refunds_total = money(Decimal(str(refunds_raw or 0)))

        expense_rows = self.session.execute(
            select(
                Expense.category,
                func.count(Expense.id),
                func.coalesce(func.sum(Expense.amount), 0),
            )
            .where(
                Expense.incurred_on >= window.local_start_date,
                Expense.incurred_on <= window.local_end_date,
            )
            .group_by(Expense.category)
            .order_by(Expense.category.asc())
        ).all()
        expenses_by_category = [
            CategoryTotal(
                category=str(row[0]),
                count=int(row[1] or 0),
                amount=money(Decimal(str(row[2] or 0))),
            )
            for row in expense_rows
        ]
        expenses_total = money(sum((e.amount for e in expenses_by_category), Decimal("0.00")))
        net = money(sales_gross - refunds_total - expenses_total)

        return FinancialReportResponse(
            period_type=window.period_type,
            label=window.label,
            timezone=str(tz),
            local_start_date=window.local_start_date,
            local_end_date=window.local_end_date,
            sales_count=sales_count,
            sales_gross=sales_gross,
            discount_total=discount_total,
            payments_total=payments_total,
            payments_by_method=payments_by_method,
            unreconciled_payments_count=unreconciled_count,
            unreconciled_payments_amount=unreconciled_amount,
            refunds_total=refunds_total,
            expenses_total=expenses_total,
            expenses_by_category=expenses_by_category,
            net_operational=net,
            disclaimer=REPORT_DISCLAIMER,
        )
