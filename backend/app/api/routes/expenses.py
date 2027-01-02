"""Expense recording routes."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentPrincipal, DbSession
from app.modules.accounting.schemas import ExpenseCreate, ExpenseResponse
from app.modules.accounting.service import AccountingService
from app.schemas.common import Page

router = APIRouter(prefix="/v1/expenses", tags=["expenses"])


@router.post("", response_model=ExpenseResponse)
def create_expense(
    body: ExpenseCreate, principal: CurrentPrincipal, session: DbSession
) -> ExpenseResponse:
    expense = AccountingService(session).create_expense(principal, body)
    return ExpenseResponse.model_validate(expense)


@router.get("", response_model=Page[ExpenseResponse])
def list_expenses(
    principal: CurrentPrincipal,
    session: DbSession,
    category: str | None = None,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[ExpenseResponse]:
    rows, total = AccountingService(session).search_expenses(
        principal,
        category=category,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )
    return Page(
        data=[ExpenseResponse.model_validate(row) for row in rows],
        page=page,
        page_size=page_size,
        total=total,
    )
