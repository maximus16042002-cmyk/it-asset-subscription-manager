"""Money and licence calculations (pure functions, no database).

All amounts are Decimal (exact). We only round to 2 decimal places when a
value is shown/returned, and totals are summed from the unrounded values
so rounding errors do not pile up.
"""
from decimal import ROUND_HALF_UP, Decimal

from app.services.dates import CYCLE_MONTHS

TWO_PLACES = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    """Round to paise using normal (half-up) rounding."""
    return Decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def monthly_equivalent(cost: Decimal, billing_cycle: str) -> Decimal:
    """Monthly: cost | Quarterly: cost/3 | Half-Yearly: cost/6 | Yearly: cost/12."""
    return Decimal(cost) / CYCLE_MONTHS[billing_cycle]


def annual_equivalent(cost: Decimal, billing_cycle: str) -> Decimal:
    """Monthly: cost*12 | Quarterly: cost*4 | Half-Yearly: cost*2 | Yearly: cost."""
    payments_per_year = 12 // CYCLE_MONTHS[billing_cycle]
    return Decimal(cost) * payments_per_year


def unused_licenses(total: int, used: int) -> int:
    return max(total - used, 0)


def license_utilization_pct(total: int, used: int) -> Decimal:
    """(used / total) * 100. total is always > 0 (DB constraint)."""
    if total <= 0:
        return Decimal(0)
    return Decimal(used) * 100 / Decimal(total)


def unused_license_monthly_cost(cost: Decimal, billing_cycle: str, total: int, used: int) -> Decimal:
    """Monthly equivalent cost * (unused / total). An estimate, not real savings."""
    if total <= 0:
        return Decimal(0)
    return monthly_equivalent(cost, billing_cycle) * unused_licenses(total, used) / total


LOW_UTILIZATION_THRESHOLD = Decimal(50)


def is_low_utilization(total: int, used: int) -> bool:
    return license_utilization_pct(total, used) < LOW_UTILIZATION_THRESHOLD
