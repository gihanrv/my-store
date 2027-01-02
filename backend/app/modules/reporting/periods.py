"""Asia/Colombo period boundaries for operational reports."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.settings import BusinessSetting

DEFAULT_TZ = "Asia/Colombo"


@dataclass(frozen=True)
class PeriodWindow:
    label: str
    period_type: str
    local_start_date: date
    local_end_date: date  # inclusive calendar end
    start_utc: datetime
    end_utc: datetime  # exclusive


def business_timezone(session: Session) -> ZoneInfo:
    row = session.scalars(
        select(BusinessSetting).where(BusinessSetting.key == "timezone")
    ).first()
    name = row.value if row is not None else DEFAULT_TZ
    try:
        return ZoneInfo(name)
    except Exception:
        return ZoneInfo(DEFAULT_TZ)


def _window(
    *,
    label: str,
    period_type: str,
    local_start: date,
    local_end_inclusive: date,
    tz: ZoneInfo,
) -> PeriodWindow:
    start_local = datetime.combine(local_start, time.min, tzinfo=tz)
    end_local = datetime.combine(local_end_inclusive + timedelta(days=1), time.min, tzinfo=tz)
    return PeriodWindow(
        label=label,
        period_type=period_type,
        local_start_date=local_start,
        local_end_date=local_end_inclusive,
        start_utc=start_local.astimezone(UTC),
        end_utc=end_local.astimezone(UTC),
    )


def daily_window(day: date, tz: ZoneInfo) -> PeriodWindow:
    return _window(
        label=day.isoformat(),
        period_type="daily",
        local_start=day,
        local_end_inclusive=day,
        tz=tz,
    )


def weekly_window(anchor: date, tz: ZoneInfo) -> PeriodWindow:
    # ISO week: Monday start
    start = anchor - timedelta(days=anchor.weekday())
    end = start + timedelta(days=6)
    return _window(
        label=f"{start.isoformat()}_to_{end.isoformat()}",
        period_type="weekly",
        local_start=start,
        local_end_inclusive=end,
        tz=tz,
    )


def monthly_window(year: int, month: int, tz: ZoneInfo) -> PeriodWindow:
    start = date(year, month, 1)
    next_month = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    end = next_month - timedelta(days=1)
    return _window(
        label=f"{year:04d}-{month:02d}",
        period_type="monthly",
        local_start=start,
        local_end_inclusive=end,
        tz=tz,
    )


def today_local(tz: ZoneInfo) -> date:
    return datetime.now(tz).date()
