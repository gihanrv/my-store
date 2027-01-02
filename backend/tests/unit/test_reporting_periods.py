"""Unit tests for Asia/Colombo report period windows."""

from __future__ import annotations

from datetime import date
from zoneinfo import ZoneInfo

from app.modules.reporting.periods import daily_window, monthly_window, weekly_window


def test_daily_window_is_exclusive_end_in_utc() -> None:
    tz = ZoneInfo("Asia/Colombo")
    window = daily_window(date(2027, 1, 1), tz)
    assert window.local_start_date == date(2027, 1, 1)
    assert window.local_end_date == date(2027, 1, 1)
    assert window.end_utc > window.start_utc
    assert (window.end_utc - window.start_utc).total_seconds() == 24 * 3600


def test_weekly_window_monday_start() -> None:
    tz = ZoneInfo("Asia/Colombo")
    # 2027-01-06 is Wednesday
    window = weekly_window(date(2027, 1, 6), tz)
    assert window.local_start_date == date(2027, 1, 4)  # Monday
    assert window.local_end_date == date(2027, 1, 10)  # Sunday


def test_monthly_window_january() -> None:
    tz = ZoneInfo("Asia/Colombo")
    window = monthly_window(2027, 1, tz)
    assert window.local_start_date == date(2027, 1, 1)
    assert window.local_end_date == date(2027, 1, 31)
    assert window.label == "2027-01"
