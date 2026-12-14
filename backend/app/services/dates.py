"""Date helpers: 'today' in IST and calendar-based renewal dates."""
import calendar
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.config import get_settings

# Months covered by one payment in each billing cycle.
CYCLE_MONTHS = {"Monthly": 1, "Quarterly": 3, "Half-Yearly": 6, "Yearly": 12}


def today_ist() -> date:
    """Today's date in the app time zone (Asia/Kolkata by default), not the server's."""
    return datetime.now(ZoneInfo(get_settings().app_timezone)).date()


def _last_day(year: int, month: int) -> int:
    return calendar.monthrange(year, month)[1]


def add_months(d: date, months: int, anchor_day: int | None = None) -> date:
    """Move `d` forward by whole calendar months.

    The day of month is kept (`anchor_day`, default d.day). If the target
    month is shorter, we use its last day:
        31 Jan + 1 month -> 28 Feb (29 in a leap year)
        15 Jan + 3 months -> 15 Apr
    """
    day = anchor_day or d.day
    month_index = d.month - 1 + months          # 0-based month count from January
    year = d.year + month_index // 12
    month = month_index % 12 + 1
    return date(year, month, min(day, _last_day(year, month)))


def next_renewal_date(current_renewal: date, billing_cycle: str, start_date: date | None = None) -> date:
    """Next renewal date after `current_renewal` for the given billing cycle.

    Uses calendar months, not a fixed number of days. To avoid "drift"
    after a short month (31 Jan -> 28 Feb -> 28 Mar ...), if the current
    renewal date sits on a month's last day because it was clamped, we go
    back to the day of month the subscription started on:
        start 31 Jan, current 28 Feb, Monthly -> 31 Mar (not 28 Mar)
    """
    months = CYCLE_MONTHS[billing_cycle]
    anchor = current_renewal.day
    if (
        start_date is not None
        and start_date.day > current_renewal.day
        and current_renewal.day == _last_day(current_renewal.year, current_renewal.month)
    ):
        anchor = start_date.day
    return add_months(current_renewal, months, anchor)
