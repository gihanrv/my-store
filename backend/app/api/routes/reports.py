"""Financial report routes (Asia/Colombo operational periods)."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query
from fastapi.responses import PlainTextResponse

from app.api.deps import CurrentPrincipal, DbSession
from app.modules.reporting.periods import (
    business_timezone,
    daily_window,
    monthly_window,
    today_local,
    weekly_window,
)
from app.modules.reporting.schemas import FinancialReportResponse
from app.modules.reporting.service import ReportingService

router = APIRouter(prefix="/v1/reports", tags=["reports"])


@router.get("/financial/summary", response_model=FinancialReportResponse)
def financial_summary(principal: CurrentPrincipal, session: DbSession) -> FinancialReportResponse:
    """Backward-compatible summary: today's daily report in business timezone."""
    tz = business_timezone(session)
    window = daily_window(today_local(tz), tz)
    return ReportingService(session).build_report(principal, window)


@router.get("/daily", response_model=FinancialReportResponse)
def daily_report(
    principal: CurrentPrincipal,
    session: DbSession,
    report_date: Annotated[date, Query(alias="date")],
) -> FinancialReportResponse:
    tz = business_timezone(session)
    return ReportingService(session).build_report(principal, daily_window(report_date, tz))


@router.get("/weekly", response_model=FinancialReportResponse)
def weekly_report(
    principal: CurrentPrincipal,
    session: DbSession,
    week_start: date | None = None,
    anchor: date | None = None,
) -> FinancialReportResponse:
    tz = business_timezone(session)
    day = week_start or anchor or today_local(tz)
    return ReportingService(session).build_report(principal, weekly_window(day, tz))


@router.get("/monthly", response_model=FinancialReportResponse)
def monthly_report(
    principal: CurrentPrincipal,
    session: DbSession,
    year: Annotated[int | None, Query(ge=2000, le=2100)] = None,
    month: Annotated[int | None, Query(ge=1, le=12)] = None,
) -> FinancialReportResponse:
    tz = business_timezone(session)
    today = today_local(tz)
    y = year if year is not None else today.year
    m = month if month is not None else today.month
    return ReportingService(session).build_report(principal, monthly_window(y, m, tz))


@router.get("/export")
def export_report(
    principal: CurrentPrincipal,
    session: DbSession,
    period: Annotated[str, Query(pattern="^(daily|weekly|monthly)$")],
    report_date: Annotated[date | None, Query(alias="date")] = None,
    week_start: date | None = None,
    year: Annotated[int | None, Query(ge=2000, le=2100)] = None,
    month: Annotated[int | None, Query(ge=1, le=12)] = None,
) -> PlainTextResponse:
    tz = business_timezone(session)
    today = today_local(tz)
    if period == "daily":
        day = report_date or today
        window = daily_window(day, tz)
    elif period == "weekly":
        window = weekly_window(week_start or today, tz)
    else:
        y = year if year is not None else today.year
        m = month if month is not None else today.month
        window = monthly_window(y, m, tz)
    csv_text = ReportingService(session).export_csv(principal, window)
    filename = f"report-{period}-{window.label}.csv"
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
